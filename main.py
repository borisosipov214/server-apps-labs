from fastapi import FastAPI

app = FastAPI(title="Server Apps Labs")

@app.get("/")
def root():
    return {"message": "Hello, FastAPI"}

@app.get("/about")
def about():
    return {"about": "Lab 1"}
