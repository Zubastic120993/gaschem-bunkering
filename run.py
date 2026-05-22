from app import create_app

app = create_app()

if __name__ == "__main__":
    import os

    desktop = os.environ.get("BUNKERING_DESKTOP") == "1"
    port = int(os.environ.get("BUNKERING_PORT", "5000"))
    app.run(
        host="127.0.0.1",
        port=port,
        debug=not desktop,
        use_reloader=not desktop,
    )
