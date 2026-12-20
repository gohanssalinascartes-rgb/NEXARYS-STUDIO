"""Structured season-one plan checks; not visual or semantic recognition."""

from collections.abc import Mapping, Sequence


# Existing IDs, names and entry episodes from characters-season01 / season01.
# Aliases resolve identity only; they do not approve proposed character designs.
_CHARACTERS = (
    (1, ("VOC-001", "Kaeryn", "Kaeryn Vhal", "Kaeryn niño")),
    (1, ("VOC-003", "Maeryn")),
    (2, ("VOC-002", "ALLY-01", "Rhaiven", "Pareja de Kaeryn")),
    (4, ("ALLY-02", "Syrel Voss")),
    (5, ("ALLY-03", "Draeven Korr")),
    (7, ("ALLY-04", "Lysara Nym")),
    (3, ("ENEMY-01", "Vaelrik Thorne")),
    (7, ("ENEMY-02", "Serath Veyl")),
    (8, ("ENEMY-03", "Mordren")),
)
_ALIASES = {
    alias.casefold(): (aliases[0], entry)
    for entry, aliases in _CHARACTERS
    for alias in aliases
}
_MAERYN_MODES = ("present", "memory", "chronicle", "narration")


def validate(episode, shots, strict=False, require_milestones=True):
    """Return errors without mutating the plan.

    Partial metadata is accepted by default. Strict mode requires actors,
    events and reveals_parentage on every shot. Actors are a list of identity
    strings or mappings with id/name/alias and optional mode; unknown names are
    not assigned invented canon. The singular event follows the events list.
    Actors are checked at shot entry, before that shot's ordered events.
    require_milestones=False omits episode-wide completion checks for fragments;
    it does not certify intraepisode state without preceding context. No initial
    state is inferred beyond the established events of earlier episodes.
    """
    errors = []
    if isinstance(episode, bool) or not isinstance(episode, int) or not 1 <= episode <= 15:
        return ["episode debe ser entero entre 1 y 15 (no bool)"]
    if not isinstance(strict, bool):
        return ["strict debe ser bool"]
    if not isinstance(require_milestones, bool):
        return ["require_milestones debe ser bool"]
    if not isinstance(shots, Sequence) or isinstance(shots, (str, bytes, bytearray)):
        return ["shots debe ser una secuencia de planos"]

    dead = episode > 3
    poisoned = episode > 12
    awakened = episode > 12
    mutual_love = False
    for i, shot in enumerate(shots):
        if not isinstance(shot, Mapping):
            errors.append(f"{i}: plano debe ser mapping")
            continue
        if strict:
            for key in ("actors", "events", "reveals_parentage"):
                if key not in shot:
                    errors.append(f"{i}: falta {key}")

        actors = shot.get("actors", [])
        if not isinstance(actors, list):
            errors.append(f"{i}: actors debe ser lista")
            actors = []
        for j, actor in enumerate(actors):
            location = f"{i}: actor {j}"
            if isinstance(actor, str):
                identities = [actor]
                mode = "present"
            elif isinstance(actor, Mapping):
                identities = [actor[key] for key in ("id", "name", "alias") if key in actor]
                mode = actor.get("mode", "present")
                if not isinstance(mode, str):
                    errors.append(f"{location}: mode debe ser string")
            else:
                errors.append(f"{location}: debe ser string o mapping")
                continue
            if not identities:
                errors.append(f"{location}: falta id, name o alias")
            known = set()
            for identity in identities:
                if not isinstance(identity, str) or not identity.strip():
                    errors.append(f"{location}: identidad debe ser string no vacío")
                    continue
                canonical = _ALIASES.get(identity.strip().casefold())
                if canonical is not None:
                    known.add(canonical)
            if len(known) > 1:
                errors.append(f"{location}: identidades contradictorias")
            for actor_id, entry in known:
                if episode < entry:
                    errors.append(f"{i}: aparición prematura")
                if actor_id == "VOC-003":
                    if mode not in _MAERYN_MODES:
                        errors.append(f"{i}: modo Maeryn inválido")
                    if dead and mode == "present":
                        errors.append(f"{i}: Maeryn fallecida")

        events = shot.get("events", [])
        if not isinstance(events, list):
            errors.append(f"{i}: events debe ser lista")
            events = []
        # Copy rather than appending into caller-owned metadata.
        events = list(events)
        if "event" in shot:
            events.append(shot["event"])
        for event in events:
            if not isinstance(event, str) or not event.strip():
                errors.append(f"{i}: evento debe ser string no vacío")
                continue
            if event == "rhaiven_poisoned":
                if episode != 12 or poisoned:
                    errors.append(f"{i}: envenenamiento fuera de continuidad")
                else:
                    poisoned = True
            elif event == "kaeryn_conscious_magic":
                if not poisoned:
                    errors.append(f"{i}: magia consciente prematura")
                else:
                    awakened = True
            elif event in ("romantic_confession", "formal_relationship"):
                errors.append(f"{i}: romance formal reservado a temporada 2")
            elif event == "mutual_love":
                if episode < 10:
                    errors.append(f"{i}: enamoramiento prematuro")
                else:
                    mutual_love = True
            elif event == "maeryn_death":
                if episode != 3 or dead:
                    errors.append(f"{i}: muerte fuera de continuidad")
                else:
                    dead = True

        parentage = shot.get("reveals_parentage", False)
        if not isinstance(parentage, bool):
            errors.append(f"{i}: reveals_parentage debe ser bool")
        elif parentage:
            errors.append(f"{i}: revelación prohibida")
        if "combat" in shot:
            combat = shot["combat"]
            # Explicit null/false keep the existing 'no combat' convention.
            if combat is None or combat is False:
                continue
            if not isinstance(combat, Mapping):
                errors.append(f"{i}: combat debe ser mapping")
                continue
            for key in ("type", "action", "reaction", "cost", "consequence"):
                value = combat.get(key)
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{i}: combate sin {key} (string no vacío)")
            if combat.get("type") not in ("sword", "magic", "mixed"):
                errors.append(f"{i}: tipo combate inválido")

    if require_milestones:
        if episode == 3 and not dead:
            errors.append("Falta muerte de Maeryn")
        if episode == 12 and not (poisoned and awakened):
            errors.append("Falta envenenamiento o despertar consciente")
        if episode == 10 and not mutual_love:
            errors.append("Falta enamoramiento mutuo")
    return errors
