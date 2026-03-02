"""Pydantic v2 models for Teams Graph API resources."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class Team(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    display_name: str = Field(alias="displayName", default="")
    description: str | None = None


class Channel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    display_name: str = Field(alias="displayName", default="")
    team_id: str = ""


class Attachment(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str = ""
    name: str = ""
    content_url: str = Field(alias="contentUrl", default="")
    content_type: str = Field(alias="contentType", default="")
    size_bytes: int | None = Field(alias="size", default=None)


class Message(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    channel_id: str = ""
    sender_name: str = ""
    body_content: str = ""
    body_content_type: str = ""
    created_datetime: datetime | None = Field(alias="createdDateTime", default=None)
    attachments: list[Attachment] = []

    @classmethod
    def from_graph(cls, data: dict, channel_id: str = "") -> Message:
        """Build a Message from a raw Graph API response dict."""
        body = data.get("body") or {}
        from_data = data.get("from") or {}
        user = from_data.get("user") or {}
        sender = user.get("displayName") or ""

        attachments = [Attachment.model_validate(a) for a in (data.get("attachments") or [])]

        return cls(
            id=str(data.get("id") or ""),
            channel_id=channel_id or "",
            sender_name=sender,
            body_content=body.get("content") or "",
            body_content_type=body.get("contentType") or "",
            created_datetime=data.get("createdDateTime"),
            attachments=attachments,
        )

    @classmethod
    def from_csa(cls, data: dict, channel_id: str = "") -> Message:
        """Build a Message from a Teams CSA internal API response dict."""
        sender = data.get("imDisplayName") or data.get("fromDisplayNameInToken") or ""
        content = data.get("content") or ""
        msg_type = data.get("messageType") or ""

        # Parse attachments from properties.files if present
        attachments = []
        props = data.get("properties") or {}
        for f in props.get("files") or []:
            if isinstance(f, dict):
                file_info = f.get("fileInfo") if isinstance(f.get("fileInfo"), dict) else {}
                attachments.append(Attachment(
                    id=f.get("id") or "",
                    name=f.get("title") or f.get("fileName") or "",
                    content_url=f.get("objectUrl") or "",
                    content_type=f.get("fileType") or "",
                    size_bytes=file_info.get("sizeInBytes"),
                ))

        created = data.get("composeTime") or data.get("originalArrivalTime")

        return cls(
            id=str(data.get("id") or ""),
            channel_id=channel_id or data.get("containerId") or "",
            sender_name=sender,
            body_content=content,
            body_content_type="html" if "html" in msg_type.lower() else "text",
            created_datetime=created,
            attachments=attachments,
        )


class Assignment(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    class_id: str = ""
    display_name: str = Field(alias="displayName", default="")
    due_datetime: datetime | None = Field(alias="dueDateTime", default=None)
    instructions: str = ""
    resources: list[str] = []

    @classmethod
    def from_graph(cls, data: dict, class_id: str = "") -> Assignment:
        """Build an Assignment from a raw Graph API response dict."""
        instructions_data = data.get("instructions") or {}
        instructions_content = ""
        if isinstance(instructions_data, dict):
            instructions_content = instructions_data.get("content") or ""

        resources = []
        for r in data.get("resources") or []:
            if isinstance(r, dict):
                resources.append(r.get("displayName") or r.get("id") or "")

        return cls(
            id=str(data.get("id") or ""),
            class_id=class_id or "",
            display_name=data.get("displayName") or "",
            due_datetime=data.get("dueDateTime"),
            instructions=instructions_content,
            resources=resources,
        )
