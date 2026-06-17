from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ..database import get_db, User, Setting
from ..auth import get_current_user
from ..schemas import SettingUpdate, SettingOut

router = APIRouter(prefix="/settings", tags=["Settings"])

def mask_api_key(api_key: str) -> str:
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "••••••••"
    return f"{api_key[:4]}••••••••{api_key[-4:]}"

@router.get("", response_model=SettingOut)
def get_settings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    setting = db.query(Setting).filter(Setting.user_id == current_user.id).first()
    if not setting:
        # Create setting if it somehow doesn't exist
        setting = Setting(user_id=current_user.id)
        db.add(setting)
        db.commit()
        db.refresh(setting)
        
    return {
        "provider": setting.provider,
        "model_name": setting.model_name,
        "api_key_masked": mask_api_key(setting.api_key_hash),
        "temperature": setting.temperature,
        "retrieval_threshold": setting.retrieval_threshold
    }

@router.post("", response_model=SettingOut)
def update_settings(
    settings_data: SettingUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    setting = db.query(Setting).filter(Setting.user_id == current_user.id).first()
    if not setting:
        setting = Setting(user_id=current_user.id)
        db.add(setting)
        
    setting.provider = settings_data.provider
    setting.model_name = settings_data.model_name
    setting.temperature = settings_data.temperature
    setting.retrieval_threshold = settings_data.retrieval_threshold
    
    # Check if a new API key was uploaded
    # If the user sends a masked representation (contains dots/asterisks), we do not update it
    if settings_data.api_key:
        key_stripped = settings_data.api_key.strip()
        if "••" not in key_stripped and "•••" not in key_stripped:
            setting.api_key_hash = key_stripped
            
    db.commit()
    db.refresh(setting)
    
    return {
        "provider": setting.provider,
        "model_name": setting.model_name,
        "api_key_masked": mask_api_key(setting.api_key_hash),
        "temperature": setting.temperature,
        "retrieval_threshold": setting.retrieval_threshold
    }
