"""A test-only PHP image with Xdebug, for the Xdebug knowledge (FEATURE-057).

The image is the pinned sandbox image plus Xdebug 3.5.3 built from PECL. The
download must match XDEBUG_SHA256, which was computed on the first download
on 2026-12-28 (trust on first use); every file of that release is identical
to the same file in github.com/xdebug/xdebug tag 3.5.3. The compiler and
headers the build installs come from Alpine's repository and are not pinned;
they build the extension and are not what the examples check. The grading
sandbox never uses this image.

The sandbox runs images by registry digest, and a local build has none, so
the image is built and run here directly with the container runtime: offline,
read-only, with the project mounted read-only.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from open_apprentice.providers.process import ProcessRequest, SubprocessExecutor
from open_apprentice_php.adapter import PHP_SANDBOX_IMAGES

XDEBUG_VERSION = "3.5.3"
XDEBUG_URL = f"https://pecl.php.net/get/xdebug-{XDEBUG_VERSION}.tgz"
XDEBUG_SHA256 = "f073de91bea046106abf4d6071c963ea71e58571df6ce58948ceca89d121cb2d"

_BUILD_SECONDS = 900
_RUN_SECONDS = 300
_REMOVE_SECONDS = 60
_OUTPUT_LIMIT = 4 << 20
# Phrases wget and apk print when the network cannot be reached.
_NETWORK_FAILURES = (
    "bad address",
    "could not resolve",
    "temporary failure",
    "network unreachable",
    "connection refused",
    "unable to fetch",
    "timed out",
)


class XdebugNetworkError(RuntimeError):
    """The image could not be built because a download could not be reached."""


def xdebug_containerfile(sha256: str) -> str:
    """The build: the pinned PHP image, the build tools, then checked Xdebug."""
    archive = f"/tmp/xdebug-{XDEBUG_VERSION}.tgz"
    return (
        f"FROM {PHP_SANDBOX_IMAGES[0].pinned_reference}\n"
        "RUN apk add --no-cache $PHPIZE_DEPS linux-headers\n"
        f"RUN wget -q -O {archive} {XDEBUG_URL} \\\n"
        f' && echo "{sha256}  {archive}" | sha256sum -c - \\\n'
        f" && pecl install {archive} \\\n"
        " && docker-php-ext-enable xdebug \\\n"
        f" && rm {archive}\n"
    )


def _run(executable: str, arguments: tuple[str, ...], seconds: int) -> tuple[int, str]:
    result = SubprocessExecutor().run(
        ProcessRequest(
            executable=executable,
            arguments=arguments,
            working_directory=Path.cwd(),
            timeout_seconds=seconds,
            output_limit_bytes=_OUTPUT_LIMIT,
        )
    )
    return result.exit_code, result.standard_output + result.standard_error


def build_xdebug_image(
    executable: str, context: Path, sha256: str = XDEBUG_SHA256
) -> str:
    """Build the image in context and return its image id.

    Raises XdebugNetworkError when a download cannot be reached, and
    RuntimeError, with the end of the build output, for any other failure,
    including a download whose SHA-256 differs.
    """
    context.mkdir(parents=True, exist_ok=True)
    (context / "Containerfile").write_text(xdebug_containerfile(sha256), "utf-8")
    iidfile = context / "image-id"
    code, output = _run(
        executable,
        (
            "build",
            "--file",
            str(context / "Containerfile"),
            "--iidfile",
            str(iidfile),
            str(context),
        ),
        _BUILD_SECONDS,
    )
    if code != 0:
        tail = "\n".join(output.splitlines()[-30:])
        if "did NOT match" not in output and any(
            phrase in output.lower() for phrase in _NETWORK_FAILURES
        ):
            raise XdebugNetworkError(tail)
        raise RuntimeError(f"the Xdebug image build failed:\n{tail}")
    return iidfile.read_text("utf-8").strip()


def run_in_image(
    executable: str,
    image_id: str,
    project: Path,
    script: str,
    name_prefix: str = "openapprentice-xdebug",
) -> str:
    """Run a shell script in /work, offline; return what it printed.

    The container is named and removed by name afterwards, whether the run
    passed, failed, or timed out: a timeout stops only the runtime client,
    and the container's first process (the shell, or PHP if the shell
    execs it) runs as PID 1, which ignores a forwarded SIGTERM it does not
    handle, so --rm alone could leave PHP running.
    """
    project.mkdir(parents=True, exist_ok=True)
    name = f"{name_prefix}-{uuid.uuid4().hex}"
    try:
        code, output = _run(
            executable,
            (
                "run",
                "--rm",
                "--name",
                name,
                "--network",
                "none",
                "--read-only",
                "--tmpfs",
                "/tmp",
                "--volume",
                f"{project}:/work:ro",
                "--workdir",
                "/work",
                image_id,
                "sh",
                "-c",
                script,
            ),
            _RUN_SECONDS,
        )
    finally:
        # Best effort: the run's own result or error is what the test reports.
        try:
            _run(executable, ("rm", "--force", name), _REMOVE_SECONDS)
        except OSError:
            pass
    if code != 0:
        raise RuntimeError(f"the run failed with exit {code}:\n{output}")
    return output
