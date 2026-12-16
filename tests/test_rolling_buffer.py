import asyncio
import tempfile
import unittest
from unittest.mock import patch

from app.rolling_buffer import RollingSegmentBuffer


class StalledProcess:
    def __init__(self, on_terminate):
        self.stderr = None
        self.returncode = None
        self.terminated = False
        self._finished = asyncio.Event()
        self._on_terminate = on_terminate

    async def wait(self):
        await self._finished.wait()
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = -15
        self._on_terminate()
        self._finished.set()

    def kill(self):
        self.terminate()


class RollingBufferTests(unittest.IsolatedAsyncioTestCase):
    async def test_stalled_recorder_is_terminated(self):
        with tempfile.TemporaryDirectory() as directory:
            buffer = RollingSegmentBuffer(None, 8, directory)
            buffer._running = True
            buffer._rtsp_url = "rtsp://example.test/stream"
            process = StalledProcess(lambda: setattr(buffer, "_running", False))

            async def create_process(*args, **kwargs):
                return process

            with (
                patch("app.rolling_buffer.RECORDER_CHECK_SECONDS", 0.01),
                patch("app.rolling_buffer.RECORDER_STALL_SECONDS", 0.04),
                patch("app.rolling_buffer.asyncio.create_subprocess_exec", create_process),
            ):
                await asyncio.wait_for(buffer._record_loop(), timeout=1)

            self.assertTrue(process.terminated)


if __name__ == "__main__":
    unittest.main()
