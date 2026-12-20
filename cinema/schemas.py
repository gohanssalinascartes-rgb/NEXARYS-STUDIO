"""Versioned CPU-only contracts. Times are integer master frames/audio samples.

These checks validate declared metadata, never the content of rendered images.
Legacy requests default to a fragment (or preview for episode 0), never silently
expand into a full episode. Optional fields do not imply an approved asset/state.
"""
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from math import ceil

from project_config import episode_info, load_config


class ValidationError(ValueError):
    pass


def integer(value, name, minimum=0, maximum=None):
    # A float from Gradio is accepted only if exact. bool and numeric strings are not.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f'{name}: se requiere un entero')
    if isinstance(value, float) and (not value.is_integer()):
        raise ValidationError(f'{name}: se requiere un entero finito')
    value = int(value)
    if value < minimum or (maximum is not None and value > maximum):
        raise ValidationError(f'{name}: fuera de rango')
    return value


def text(value, name, maximum=200000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValidationError(f'{name}: texto vacío, inválido o demasiado largo')
    return value.strip()


def mapping(value, name):
    if not isinstance(value, dict):
        raise ValidationError(f'{name}: se requiere un objeto')
    return value


@dataclass(frozen=True)
class GenerationRequest:
    mode: str
    episode: int
    seconds: int
    prompt: str
    profile: str
    scope: str
    resolution: str
    fps: int
    speaker: str = ''
    text: str = ''
    dialogue: str = ''
    schema_version: int = 1

    @classmethod
    def from_dict(cls, value):
        d = mapping(value, 'solicitud')
        config = load_config()
        if type(d.get('schema_version', 1)) is not int or d.get('schema_version', 1) != 1:
            raise ValidationError('Versión de solicitud no compatible')
        mode = d.get('mode', 'video')
        if mode not in config['modes']:
            raise ValidationError('Modo inválido')
        episode = integer(d.get('episode', 0), 'episode', 0, 15)
        scope = d.get('scope', 'fragment' if episode else 'preview')
        if scope not in ('episode', 'fragment', 'preview'):
            raise ValidationError('scope: episode, fragment o preview')
        if (scope == 'episode' and not episode) or (scope == 'preview' and episode):
            raise ValidationError('Episodio y alcance incompatibles')
        default_seconds = (episode_info(episode)['duration'] * 60 if scope == 'episode' else 30)
        seconds = integer(d.get('seconds', default_seconds), 'seconds', 5, 2700)
        if scope == 'episode' and seconds < config['episode_seconds']['min']:
            raise ValidationError('Un episodio completo debe durar 35–45 minutos; usa fragment para una muestra')
        if scope == 'preview' and seconds > config['preview_seconds']['max']:
            raise ValidationError('Prueba libre: máximo 180 segundos')
        if mode in ('pretrained', 'fast_preview', 'audio_test') and (episode or scope != 'preview'):
            raise ValidationError('Este modo es solo una prueba libre')
        if mode == 'pretrained' and seconds != config['pretrained_seconds']:
            raise ValidationError('V21 solo admite 30 segundos; no se cambiará tu duración silenciosamente')
        profile = d.get('profile', 'Automático')
        if profile not in config['profiles']:
            raise ValidationError('Perfil de rendimiento inválido')
        master = config['master']
        resolution = d.get('resolution', master['resolution'])
        fps = integer(d.get('fps', master['fps']), 'fps', 1, 120)
        if resolution != master['resolution'] or fps != master['fps']:
            raise ValidationError('Perfil de montaje disponible: 720p24. Otras entregas aún no están validadas')
        prompt = d.get('prompt', '')
        if mode != 'audio_test':
            prompt = text(prompt, 'prompt')
        elif not isinstance(prompt, str):
            raise ValidationError('prompt debe ser texto')
        speaker = d.get('speaker', '')
        line = d.get('text', '')
        dialogue = d.get('dialogue', '')
        if any(not isinstance(v, str) for v in (speaker, line, dialogue)):
            raise ValidationError('speaker, text y dialogue deben ser texto')
        if mode == 'audio_test':
            speaker = text(speaker, 'speaker', 120)
            line = text(line, 'text', 1200)
        if mode == 'pretrained':
            dialogue = text(dialogue, 'dialogue', 5000)
        return cls(mode, episode, seconds, prompt, profile, scope, resolution, fps,
                   speaker, line, dialogue)

    def to_dict(self):
        return asdict(self)


def frame_spans(seconds, fps=24):
    """Quantize boundaries, not individual durations, avoiding cumulative drift."""
    seconds = integer(seconds, 'seconds', 5, 2700)
    fps = integer(fps, 'fps', 1, 120)
    native = load_config()['native_clip']
    clip = Fraction(native['frames'], native['fps'])
    count = ceil(Fraction(seconds, 1) / clip)
    total = seconds * fps
    boundaries = [min(total, int(i * clip * fps)) for i in range(count + 1)]
    boundaries[-1] = total
    return [(boundaries[i], boundaries[i + 1] - boundaries[i]) for i in range(count)]


def frame_to_sample(frame, fps=24, sample_rate=48000):
    return (integer(frame, 'frame') * integer(sample_rate, 'sample_rate', 1)) // integer(fps, 'fps', 1)


@dataclass(frozen=True)
class Dialogue:
    speaker: str
    text: str

    @classmethod
    def from_dict(cls, value):
        d = mapping(value, 'diálogo')
        return cls(text(d.get('speaker'), 'speaker', 120), text(d.get('text'), 'text', 5000))


@dataclass(frozen=True)
class SceneState:
    """Unknown state is explicit: no prior render/canon is assumed approved."""
    status: str = 'unknown'
    characters: dict = field(default_factory=dict)
    location: str | None = None
    inventory: dict = field(default_factory=dict)
    knowledge: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, value):
        d = mapping(value, 'estado')
        if d.get('status', 'unknown') not in ('unknown', 'proposed', 'approved'):
            raise ValidationError('Estado: status inválido')
        for key in ('characters', 'inventory', 'knowledge'):
            mapping(d.get(key, {}), key)
        if d.get('location') is not None and not isinstance(d['location'], str):
            raise ValidationError('Estado: location debe ser texto o null')
        return cls(**{key: d[key] for key in cls.__dataclass_fields__ if key in d})


@dataclass(frozen=True)
class Asset:
    id: str
    path: str
    revision: str
    license: str
    status: str = 'proposed'

    def __post_init__(self):
        for key in ('id', 'path', 'revision', 'license'):
            text(getattr(self, key), key)
        if self.status not in ('proposed', 'approved', 'revoked'):
            raise ValidationError('Estado de activo inválido')


@dataclass(frozen=True)
class Voice:
    id: str
    kind: str
    authorization_status: str = 'pending'
    authorization_reference: str | None = None

    def __post_init__(self):
        text(self.id, 'voice.id', 120)
        if self.kind not in ('authorized_clone', 'original_synthetic'):
            raise ValidationError('Tipo de voz inválido')
        if self.authorization_status not in ('pending', 'approved', 'revoked'):
            raise ValidationError('Autorización de voz inválida')
        if self.kind == 'authorized_clone' and self.authorization_status == 'approved':
            text(self.authorization_reference, 'Referencia de autorización')


@dataclass(frozen=True)
class Event:
    name: str
    frame: int
    status: str = 'proposed'

    def __post_init__(self):
        text(self.name, 'evento')
        integer(self.frame, 'evento.frame')
        if self.status not in ('proposed', 'approved', 'pending'):
            raise ValidationError('Estado de evento inválido')


@dataclass(frozen=True)
class Sequence:
    id: str
    shot_ids: tuple[str, ...]

    def __post_init__(self):
        text(self.id, 'sequence.id')
        if not self.shot_ids or any(not isinstance(s, str) or not s.strip() for s in self.shot_ids):
            raise ValidationError('Secuencia sin planos válidos')
        if len(set(self.shot_ids)) != len(self.shot_ids):
            raise ValidationError('Secuencia con planos duplicados')


def validate_shot(value):
    """Validate the renderer's flat shot shape, preserving extra editorial fields."""
    s = mapping(value, 'plano')
    text(s.get('visual'), 'visual')
    if not isinstance(s.get('dialogue'), list):
        raise ValidationError('dialogue debe ser lista')
    for line in s['dialogue']:
        Dialogue.from_dict(line)
    for key in ('actors', 'events', 'sound_effects'):
        if not isinstance(s.get(key), list):
            raise ValidationError(f'{key} debe ser lista explícita')
    for actor in s['actors']:
        a = mapping(actor, 'actor')
        text(a.get('id'), 'actor.id', 120)
        if a.get('mode') not in ('present', 'memory', 'chronicle', 'narration'):
            raise ValidationError('actor.mode inválido')
    actor_ids = {actor['id'] for actor in s['actors']}
    if any(line['speaker'] not in actor_ids for line in s['dialogue']):
        raise ValidationError('Cada hablante debe declararse también en actors con su mismo ID')
    if any(not isinstance(e, str) or not e.strip() for e in s['events']):
        raise ValidationError('events debe contener nombres de evento')
    if any(kind not in ('wind', 'fire', 'magic', 'impact') for kind in s['sound_effects']):
        raise ValidationError('Efecto de sonido no admitido')
    for key in ('music', 'lip_sync', 'reveals_parentage'):
        if type(s.get(key)) is not bool:
            raise ValidationError(f'{key} debe ser booleano explícito')
    for key in ('state_in', 'state_out'):
        SceneState.from_dict(s.get(key))
    if s['lip_sync'] and (len(s['dialogue']) != 1 or s.get('visible_speaker') != s['dialogue'][0]['speaker']):
        raise ValidationError('Lip sync requiere exactamente un hablante visible')
    return s


def validate_plan(value):
    plan = mapping(value, 'plan')
    if type(plan.get('schema_version')) is not int or plan['schema_version'] != 1:
        raise ValidationError('Versión de plan inválida')
    seconds = integer(plan.get('target_seconds'), 'target_seconds', 5, 2700)
    fps = integer(plan.get('fps'), 'fps', 1, 120)
    shots = plan.get('shots')
    if not isinstance(shots, list) or not shots:
        raise ValidationError('Plan sin planos')
    cursor = 0
    seen = set()
    for shot in shots:
        validate_shot(shot)
        ident = text(shot.get('id'), 'shot.id', 120)
        if ident in seen:
            raise ValidationError('ID de plano duplicado')
        seen.add(ident)
        start = integer(shot.get('start_frame'), 'start_frame')
        duration = integer(shot.get('duration_frames'), 'duration_frames', 1)
        if start != cursor:
            raise ValidationError('Timeline con huecos o solapamientos')
        cursor += duration
    if cursor != seconds * fps:
        raise ValidationError('La duración de los planos no coincide con la solicitada')
    sequences = plan.get('sequences')
    if not isinstance(sequences, list) or not sequences:
        raise ValidationError('Plan sin secuencias')
    sequence_ids, covered = set(), []
    for sequence in sequences:
        d = mapping(sequence, 'secuencia')
        if not isinstance(d.get('shot_ids'), list):
            raise ValidationError('sequence.shot_ids debe ser lista')
        item = Sequence(d.get('id'), tuple(d['shot_ids']))
        if item.id in sequence_ids:
            raise ValidationError('ID de secuencia duplicado')
        sequence_ids.add(item.id)
        covered.extend(item.shot_ids)
    if covered != [shot['id'] for shot in shots]:
        raise ValidationError('Secuencias no cubren todos los planos en orden')
    return plan
