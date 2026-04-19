from fastapi import FastAPI

app = FastAPI(title="httphive")

@app.get("/health")
def health():
    return {"status": "ok"}

def start():
    import uvicorn
    uvicorn.run("httphive_backend.main:app", host="0.0.0.0", port=8000, reload=True)

if __name__ == "__main__":
    start()
