"""The ``Clock`` port on the time of the host."""

import time


class SystemClock:
    """The ``Clock`` port on this host: the system time and a real wait."""

    def now(self) -> float:
        """Give the time now.

        Returns:
            Seconds since the epoch.
        """
        return time.time()

    def sleep(self, seconds: float) -> None:
        """Wait.

        Args:
            seconds: The time to wait.
        """
        time.sleep(seconds)
