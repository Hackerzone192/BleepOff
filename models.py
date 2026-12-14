from enum import Enum
from pydantic import BaseModel, Field, field_validator

class MappingStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"

class TrackMapping(BaseModel):
    source_uri: str
    replacement_uri: str
    source_title: str = ""
    replacement_title: str = ""
    status: MappingStatus = MappingStatus.pending

    @field_validator("source_uri", "replacement_uri")
    @classmethod
    def validate_spotify_uri(cls, value: str) -> str:
        if not value.startswith("spotify:track:"):
            raise ValueError("Expected a Spotify track URI")
        return value

class MappingSubmission(BaseModel):
    source_uri: str
    replacement_uri: str
    source_title: str = Field(default="", max_length=300)
    replacement_title: str = Field(default="", max_length=300)
