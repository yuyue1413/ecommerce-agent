from typing import TypedDict


class LangGraphPayload(TypedDict, total=False):
    state: dict
    events: list[dict]
