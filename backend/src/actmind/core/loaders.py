from pathlib import Path

import yaml
from pydantic import BaseModel


def load_yaml(path: Path, schema: type[BaseModel]):
    with path.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    return schema.model_validate(data)

