"""One trusted candidate invocation per process; not a security sandbox."""
import contextlib
import importlib.util
import io
import json
import pathlib
import sys

class BoundedLog(io.StringIO):
    def write(self, text):
        # Capture only the first 4 KiB of Python-level logging.
        room = max(0, 4096 - self.tell())
        super().write(text[:room])
        return len(text)

def main():
    log = BoundedLog()
    try:
        request = json.load(sys.stdin)
        path = pathlib.Path(request["candidate"]).resolve()
        if path.suffix != ".py" or not path.is_file():
            raise ValueError("candidate must be an existing Python file")
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            spec = importlib.util.spec_from_file_location("candidate", path)
            module = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(path.parent))
            spec.loader.exec_module(module)
            value = getattr(module, request["function"])(*request["args"])
        result = {"ok": True, "value": value, "log": log.getvalue()}
        output = json.dumps(result, allow_nan=False)
        if len(output.encode("utf-8")) > 65536:
            raise ValueError("candidate result exceeds 64 KiB")
    except BaseException as exc:
        output = json.dumps({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:1000]}", "log": log.getvalue()})
    sys.stdout.write(output)

if __name__ == "__main__":
    main()
