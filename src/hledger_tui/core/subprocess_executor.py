"""Run external commands (hledger) with the standard library subprocess module."""

import subprocess
from typing import Any, Dict, List


class CommandError(Exception):
    """Raised when a command exits with a non-zero status."""

    def __init__(self, command: List[str], returncode: int, stderr: str = ""):
        self.command = command
        self.returncode = returncode
        self.stderr = stderr
        message = f"Command '{' '.join(command)}' failed with exit code {returncode}"
        if stderr:
            message += f"\nStderr: {stderr}"
        super().__init__(message)


class SubprocessExecutor:
    """Run a command and return its standard output as text."""

    @staticmethod
    def _kwargs_to_args(kwargs: Dict[str, Any]) -> List[str]:
        """Render keyword arguments as command-line arguments.

        This is the inverse of ``HLedger._parse_extra_options``:

        - ``True`` is a flag without a value
        - ``False`` and ``None`` are omitted
        - any other value is passed as a separate argument after the flag
        - single-character keys become ``-k``, longer keys ``--key`` with
          underscores turned into dashes

        Examples:
            {'cost': True} -> ['--cost']
            {'depth': 3} -> ['--depth', '3']
            {'no_total': True} -> ['--no-total']
            {'V': True} -> ['-V']
            {'b': '2024-01-01'} -> ['-b', '2024-01-01']
        """
        args: List[str] = []
        for key, value in kwargs.items():
            if value is False or value is None:
                continue
            args.append(f"-{key}" if len(key) == 1 else f"--{key.replace('_', '-')}")
            if value is not True:
                args.append(str(value))
        return args

    def run(self, command: List[str], **kwargs: Any) -> str:
        """Run ``command`` followed by ``kwargs`` rendered as flags.

        Output is always decoded as UTF-8 and stdin is closed, so the child
        can never wait for input on the terminal the TUI is drawing on.

        Args:
            command: Program and positional arguments (e.g. ``["hledger", "balance"]``).
            **kwargs: Flags appended after ``command``, see ``_kwargs_to_args``.

        Returns:
            The command's standard output.

        Raises:
            FileNotFoundError: If the program is not found on the PATH.
            CommandError: If the command exits with a non-zero status.
        """
        argv = [*command, *self._kwargs_to_args(kwargs)]
        try:
            result = subprocess.run(
                argv,
                capture_output=True,
                encoding="utf-8",
                stdin=subprocess.DEVNULL,
                check=False,
            )
        except FileNotFoundError as e:
            raise FileNotFoundError(
                f"Command '{argv[0]}' not found: make sure it is installed and on your PATH"
            ) from e
        if result.returncode != 0:
            raise CommandError(argv, result.returncode, result.stderr)
        return result.stdout
