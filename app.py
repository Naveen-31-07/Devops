from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Demo Git API", version="1.0.0")


class Item(BaseModel):
    name: str
    description: str | None = None


# Sample in-memory database
items_db = [
    {"id": 1, "name": "Sample Item", "description": "First test entry"}
]


@app.get("/")
def health_check():
    return {"status": "ok", "message": "Demo API is running!"}


@app.get("/items")
def get_items():
    return {"items": items_db}


@app.post("/items")
def create_item(item: Item):
    new_item = {"id": len(items_db) + 1, **item.model_dump()}
    items_db.append(new_item)
    return {"message": "Item created", "item": new_item}
