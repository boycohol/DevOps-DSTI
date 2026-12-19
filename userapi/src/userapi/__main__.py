import sys

import uvicorn
from pydantic import ValidationError

from userapi.config import Settings
from userapi.main import create_app


def main() -> None:
    try:
        settings = Settings.from_environment()
    except ValidationError as error:
        # Only the name and reason: the rejected value may contain a password.
        problems = [f"  {str(e['loc'][0]).upper()}: {e['msg']}" for e in error.errors()]
        sys.exit("\n".join(["Invalid settings:", *problems]))
    # All interfaces, so that a VM or container can forward to the application.
    uvicorn.run(create_app(settings), host="0.0.0.0", port=settings.port)


if __name__ == "__main__":
    main()
