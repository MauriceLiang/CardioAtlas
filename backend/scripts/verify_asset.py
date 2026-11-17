import json

from app.assets import verify_model_asset


if __name__ == "__main__":
    print(json.dumps(verify_model_asset(), ensure_ascii=False, indent=2))
