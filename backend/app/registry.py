"""Model registry — strict allowlist, lazy init."""
import logging
from typing import Dict, Optional
from app.security import ALLOWED_MODELS, validate_model_id, safe_model_db_path

logger = logging.getLogger(__name__)


class ModelRegistry:
    def __init__(self):
        self._configs: Dict[str, dict] = {}
        self._instances: Dict[str, object] = {}

    def register(self, model_id: str, agent_class, meta: dict):
        if model_id not in ALLOWED_MODELS:
            raise ValueError(f"Cannot register unknown model: {model_id}")
        self._configs[model_id] = {"cls": agent_class, "meta": meta}
        logger.info("Registered model: %s", model_id)

    def get(self, model_id: str):
        validate_model_id(model_id)  # raises 400 if invalid
        if model_id not in self._instances:
            cfg = self._configs.get(model_id)
            if not cfg:
                from fastapi import HTTPException
                raise HTTPException(status_code=404, detail="Model not configured.")
            db = safe_model_db_path(model_id)
            self._instances[model_id] = cfg["cls"](model_id=model_id, db_path=db)
        return self._instances[model_id]

    def list_all(self):
        return [
            {
                "id": mid,
                "name": cfg["meta"].get("name", mid.title()),
                "description": cfg["meta"].get("description", ""),
                "avatar": cfg["meta"].get("avatar", ""),
                "tools": cfg["meta"].get("tools", []),
            }
            for mid, cfg in self._configs.items()
        ]


registry = ModelRegistry()
