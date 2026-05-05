import os
from app import create_app

app = create_app()


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 5000))

    from waitress import serve
    print(f" * Workshop Asset Tracker running on http://{host}:{port}")
    print(f" * Press Ctrl+C to quit")
    serve(app, host=host, port=port, threads=4)
