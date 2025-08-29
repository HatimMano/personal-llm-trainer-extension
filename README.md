# Personal LLM Trainer

Extension Firefox permettant d'injecter du contenu web pour entraîner un LLM 1-bit personnalisé.

## Structure

- `firefox-extension/` - Extension Firefox pour extraire le contenu web
- `backend/` - API FastAPI pour le traitement et l'entraînement

## Installation

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Extension Firefox
1. Ouvrir Firefox
2. Aller sur `about:debugging`
3. Cliquer sur "This Firefox"
4. Cliquer sur "Load Temporary Add-on"
5. Sélectionner le fichier `manifest.json` dans `firefox-extension/`

## Usage

1. Naviguer sur une page web avec du contenu intéressant
2. Cliquer sur l'icône de l'extension
3. Cliquer sur "Inject Page Content"
4. Le contenu est envoyé au backend pour traitement et entraînement
