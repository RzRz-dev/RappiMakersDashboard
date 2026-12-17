from fastapi import FastAPI

def create_app(df=None):
    app = FastAPI(title="Rappi Availability API")

    @app.get("/health")
    def health():
        return {"status": "ok", "points": 0 if df is None else int(len(df))}

    return app

app = create_app()
