import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
from dataclasses import dataclass

@dataclass
class ModelVersion:
    version: str
    accuracy: float
    created_at: datetime
    iteration: int
    metadata: Dict[str, Any]

class ModelVersionManager:
    def __init__(self):
        self.versions_dir = Path("model_versions")
        self.versions_dir.mkdir(exist_ok=True)
        
    async def get_current_model(self, user_id: str) -> ModelVersion:
        """Get current active model for user"""
        version_file = self.versions_dir / f"{user_id}_current.json"
        
        if not version_file.exists():
            # Create initial version
            return ModelVersion(
                version="1.0",
                accuracy=0.0,
                created_at=datetime.utcnow(),
                iteration=0,
                metadata={}
            )
        
        with open(version_file, 'r') as f:
            data = json.load(f)
            
        return ModelVersion(**data)
    
    async def should_update_model(
        self,
        user_id: str,
        new_accuracy: float,
        new_version: str
    ) -> bool:
        """
        Determine if new model should replace current
        """
        current = await self.get_current_model(user_id)
        
        # Update if accuracy improved by at least 1%
        threshold = 1.0
        return new_accuracy > (current.accuracy + threshold)
    
    async def update_current_model(
        self,
        user_id: str,
        version: str,
        accuracy: float,
        metadata: Dict[str, Any]
    ):
        """Update current model version"""
        # Archive current version
        await self._archive_version(user_id)
        
        # Save new current version
        version_file = self.versions_dir / f"{user_id}_current.json"
        current = await self.get_current_model(user_id)
        
        new_version = {
            "version": version,
            "accuracy": accuracy,
            "created_at": datetime.utcnow().isoformat(),
            "iteration": current.iteration + 1,
            "metadata": metadata
        }
        
        with open(version_file, 'w') as f:
            json.dump(new_version, f, indent=2)
    
    async def rollback(self, user_id: str) -> Dict[str, Any]:
        """Rollback to previous model version"""
        history = await self.get_history(user_id, limit=2)
        
        if len(history) < 2:
            return {
                "success": False,
                "error": "No previous version available"
            }
        
        # Get previous version (second in history)
        previous = history[1]
        
        # Make it current
        await self.update_current_model(
            user_id=user_id,
            version=previous['version'],
            accuracy=previous['accuracy'],
            metadata=previous.get('metadata', {})
        )
        
        return {
            "success": True,
            "version": previous['version'],
            "accuracy": previous['accuracy']
        }
    
    async def get_history(
        self, 
        user_id: str, 
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get model version history"""
        history_file = self.versions_dir / f"{user_id}_history.json"
        
        if not history_file.exists():
            return []
        
        with open(history_file, 'r') as f:
            history = json.load(f)
        
        return history[:limit]
    
    async def archive_failed_attempt(
        self,
        user_id: str,
        version: str,
        reason: str
    ):
        """Archive a failed training attempt"""
        failed_dir = self.versions_dir / "failed"
        failed_dir.mkdir(exist_ok=True)
        
        failed_file = failed_dir / f"{user_id}_{version}.json"
        
        with open(failed_file, 'w') as f:
            json.dump({
                "version": version,
                "reason": reason,
                "timestamp": datetime.utcnow().isoformat()
            }, f, indent=2)
    
    async def _archive_version(self, user_id: str):
        """Archive current version to history"""
        current = await self.get_current_model(user_id)
        history_file = self.versions_dir / f"{user_id}_history.json"
        
        if history_file.exists():
            with open(history_file, 'r') as f:
                history = json.load(f)
        else:
            history = []
        
        # Add current to history
        history.insert(0, {
            "version": current.version,
            "accuracy": current.accuracy,
            "created_at": current.created_at.isoformat() 
                if isinstance(current.created_at, datetime) 
                else current.created_at,
            "iteration": current.iteration,
            "metadata": current.metadata
        })
        
        # Keep only last 50 versions
        history = history[:50]
        
        with open(history_file, 'w') as f:
            json.dump(history, f, indent=2)