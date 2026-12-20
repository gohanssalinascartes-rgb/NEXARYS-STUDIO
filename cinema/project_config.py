"""Shared, offline project configuration. Importing this module has no side effects."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_config():
    config = json.loads((ROOT / 'project-config.json').read_text(encoding='utf-8'))
    if config.get('schema_version') != 1:
        raise ValueError('Versión de configuración no compatible')
    return config


def load_season():
    return json.loads((ROOT / 'season01.json').read_text(encoding='utf-8'))


def episode_info(episode):
    if type(episode) is not int or not 1 <= episode <= 15:
        raise ValueError('Episodio oficial: entero 1–15')
    for item in load_season()['episodes']:
        if item['id'] == episode:
            return item
    raise ValueError('Episodio no configurado')


def public_config():
    """Build the web snapshot from the same configuration and season as the backend."""
    config = load_config()
    season = load_season()
    return {**config, 'episodes': season['episodes'], 'voices': season['voices']}


def pending_decisions():
    return [item for item in load_config()['canon_decisions'] if item['status'] != 'approved']
