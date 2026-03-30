from manualocr import create_app


app = create_app()


if __name__ == "__main__":
    settings = app.extensions["settings"]
    app.run(
        host="127.0.0.1",
        port=8000,
        debug=settings.app_debug,
        use_reloader=settings.app_debug,
        threaded=False,
    )
