from fastapi import FastAPI, HTTPException
from .models import TrackMapping, MappingSubmission, MappingStatus

app = FastAPI(title="BleepOff API", version="0.1.0")
mappings: dict[str, TrackMapping] = {}

@app.get("/health")
def health():
    return {"status": "ok", "project": "BleepOff"}

@app.get("/mappings/{source_uri:path}")
def get_mapping(source_uri: str):
    item = mappings.get(source_uri)
    if not item or item.status != MappingStatus.approved:
        raise HTTPException(status_code=404, detail="No approved mapping found")
    return item

@app.post("/mappings", response_model=TrackMapping)
def submit_mapping(payload: MappingSubmission):
    item = TrackMapping(**payload.model_dump(), status=MappingStatus.pending)
    mappings[item.source_uri] = item
    return item

@app.post("/mappings/{source_uri:path}/approve")
def approve_mapping(source_uri: str):
    item = mappings.get(source_uri)
    if not item:
        raise HTTPException(status_code=404, detail="Mapping not found")
    item.status = MappingStatus.approved
    return item
