"""A test-only PHP-FPM image, for the operations knowledge (FEATURE-059).

The image is the official PHP 8.5.14 FPM image, pinned by digest, the same
PHP build as the pinned sandbox image, plus pcntl built from the PHP source
the image ships and Alpine's fcgi package for its cgi-fcgi client. The
compiler, headers, and fcgi come from Alpine's repository and are not
pinned; they build pcntl and send requests, and are not what the tests
check. The grading sandbox never uses this image.

The image is built and run with the container runtime directly, offline and
read-only, through php_xdebug.run_in_image, which names each container and
removes it afterwards.
"""

from __future__ import annotations

import shlex
from pathlib import Path

from php_xdebug import _NETWORK_FAILURES, _run, run_in_image

FPM_IMAGE = (
    "docker.io/library/php:8.5.14-fpm-alpine"
    "@sha256:5773ad51c021843cfb14c27c52b65ac090eb246ff49e46431379dee1b4cefe9c"
)
NAME_PREFIX = "openapprentice-fpm"
LISTEN = "127.0.0.1:9000"
_BUILD_SECONDS = 900

# The pool every request test uses. It runs as the master's user (root,
# allowed by php-fpm -R), so the slow log can attach to a worker without
# CAP_SYS_PTRACE.
FPM_CONF = f"""\
[global]
error_log = /tmp/fpm.log
daemonize = yes

[probe]
user = root
listen = {LISTEN}
pm = static
pm.max_children = 1
pm.status_path = /status
slowlog = /tmp/slow.log
request_slowlog_timeout = 1s
catch_workers_output = yes
"""

# Start FPM with /work/fpm.conf and wait until it accepts connections.
FPM_START = """\
set -u
php-fpm -R -y /work/fpm.conf || exit 1
for _ in $(seq 100); do
    php -r '$s = @fsockopen("127.0.0.1", 9000); exit($s ? 0 : 1);' && break
    sleep 0.1
done
"""


class FpmNetworkError(RuntimeError):
    """The image could not be built because a download could not be reached."""


def fpm_containerfile() -> str:
    """The build: the pinned FPM image, the build tools and fcgi, then pcntl."""
    return (
        f"FROM {FPM_IMAGE}\n"
        "RUN apk add --no-cache $PHPIZE_DEPS linux-headers fcgi \\\n"
        " && docker-php-ext-install pcntl\n"
    )


def build_fpm_image(executable: str, context: Path) -> str:
    """Build the image in context and return its image id.

    Raises FpmNetworkError when a download cannot be reached, and
    RuntimeError, with the end of the build output, for any other failure.
    """
    context.mkdir(parents=True, exist_ok=True)
    (context / "Containerfile").write_text(fpm_containerfile(), "utf-8")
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
        if any(phrase in output.lower() for phrase in _NETWORK_FAILURES):
            raise FpmNetworkError(tail)
        raise RuntimeError(f"the FPM image build failed:\n{tail}")
    return iidfile.read_text("utf-8").strip()


def run_in_fpm_image(executable: str, image_id: str, project: Path, script: str) -> str:
    """Run a shell script in /work of the FPM image, offline; return its output."""
    return run_in_image(executable, image_id, project, script, name_prefix=NAME_PREFIX)


def fcgi_request(script_filename: str, script_name: str | None = None) -> str:
    """The shell line sending one GET request to the pool; prints the response."""
    name = script_name if script_name is not None else script_filename
    return (
        f"SCRIPT_FILENAME={shlex.quote(script_filename)} "
        f"SCRIPT_NAME={shlex.quote(name)} REQUEST_METHOD=GET QUERY_STRING= "
        f"cgi-fcgi -bind -connect {LISTEN}"
    )
