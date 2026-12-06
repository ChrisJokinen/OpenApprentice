"""Controlled, shell-free execution for local provider CLI processes."""

from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Protocol


@dataclass(frozen=True)
class ProcessRequest:
    executable: str
    arguments: tuple[str, ...]
    working_directory: Path
    timeout_seconds: int
    output_limit_bytes: int
    environment: Mapping[str, str] | None = None
    standard_input: str | None = None


@dataclass(frozen=True)
class ProcessResult:
    standard_output: str
    standard_error: str
    exit_code: int | None
    duration_seconds: float
    timed_out: bool = False
    cancelled: bool = False
    output_limit_exceeded: bool = False


class ProcessExecutor(Protocol):
    def run(
        self,
        request: ProcessRequest,
        cancellation_event: threading.Event | None = None,
    ) -> ProcessResult: ...


class SubprocessExecutor:
    """Run a bounded process with explicit arguments and no shell."""

    def run(
        self,
        request: ProcessRequest,
        cancellation_event: threading.Event | None = None,
    ) -> ProcessResult:
        started = time.monotonic()
        environment = None
        if request.environment is not None:
            environment = os.environ.copy()
            environment.update(request.environment)
        process = subprocess.Popen(
            [request.executable, *request.arguments],
            cwd=request.working_directory,
            env=environment,
            stdin=(
                subprocess.PIPE
                if request.standard_input is not None
                else subprocess.DEVNULL
            ),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            start_new_session=(os.name == "posix"),
        )
        if process.stdout is None or process.stderr is None:
            process.kill()
            raise OSError("Could not capture provider process output.")

        captured = {"stdout": bytearray(), "stderr": bytearray()}
        state_lock = threading.Lock()
        output_limit_exceeded = threading.Event()
        captured_bytes = 0

        def drain(stream: BinaryIO, key: str) -> None:
            nonlocal captured_bytes
            while True:
                chunk = stream.read(8192)
                if not chunk:
                    return
                with state_lock:
                    remaining = request.output_limit_bytes - captured_bytes
                    if remaining > 0:
                        captured[key].extend(chunk[:remaining])
                        captured_bytes += min(len(chunk), remaining)
                    if len(chunk) > remaining:
                        output_limit_exceeded.set()

        stdout_thread = threading.Thread(
            target=drain, args=(process.stdout, "stdout"), daemon=True
        )
        stderr_thread = threading.Thread(
            target=drain, args=(process.stderr, "stderr"), daemon=True
        )
        stdout_thread.start()
        stderr_thread.start()
        stdin_thread: threading.Thread | None = None
        input_stream = process.stdin
        input_text = request.standard_input
        input_errors: list[OSError] = []
        if input_text is not None and input_stream is not None:

            def send_input(stream: BinaryIO, text: str) -> None:
                try:
                    stream.write(text.encode("utf-8"))
                    stream.flush()
                except OSError as exc:
                    input_errors.append(exc)
                finally:
                    try:
                        stream.close()
                    except OSError as exc:
                        input_errors.append(exc)

            stdin_thread = threading.Thread(
                target=send_input, args=(input_stream, input_text), daemon=True
            )
            stdin_thread.start()

        deadline = started + request.timeout_seconds
        timed_out = False
        cancelled = False
        while process.poll() is None:
            if output_limit_exceeded.is_set():
                self._terminate(process)
                break
            if cancellation_event is not None and cancellation_event.is_set():
                cancelled = True
                self._terminate(process)
                break
            if time.monotonic() >= deadline:
                timed_out = True
                self._terminate(process)
                break
            time.sleep(0.02)

        exit_code = process.wait()
        stdout_thread.join(timeout=1)
        stderr_thread.join(timeout=1)
        if stdin_thread is not None:
            stdin_thread.join(timeout=1)
        if (
            input_errors
            and not timed_out
            and not cancelled
            and not output_limit_exceeded.is_set()
        ):
            raise OSError("Could not send the request to the provider CLI.") from (
                input_errors[0]
            )
        duration = time.monotonic() - started
        return ProcessResult(
            standard_output=bytes(captured["stdout"]).decode("utf-8", errors="replace"),
            standard_error=bytes(captured["stderr"]).decode("utf-8", errors="replace"),
            exit_code=exit_code,
            duration_seconds=duration,
            timed_out=timed_out,
            cancelled=cancelled,
            output_limit_exceeded=output_limit_exceeded.is_set(),
        )

    @staticmethod
    def _terminate(process: subprocess.Popen[bytes]) -> None:
        if process.poll() is not None:
            return
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGTERM)
            else:
                process.terminate()
            process.wait(timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            try:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
            except OSError:
                process.kill()
            process.wait()
