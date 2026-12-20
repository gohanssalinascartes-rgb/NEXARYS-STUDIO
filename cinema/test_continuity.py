import copy
import unittest
from collections import UserDict

try:
    from .continuity import validate
except ImportError:
    from continuity import validate


class CanonTests(unittest.TestCase):
    def test_magic_early(self):
        self.assertTrue(validate(4, [{'events': ['kaeryn_conscious_magic']}]))

    def test_poison_order(self):
        self.assertFalse(validate(12, [
            {'events': ['rhaiven_poisoned']},
            {'events': ['kaeryn_conscious_magic']},
        ]))

    def test_death(self):
        self.assertTrue(validate(4, [{'actors': [{'id': 'VOC-003', 'mode': 'present'}]}]))

    def test_romance(self):
        self.assertTrue(validate(11, [{'events': ['romantic_confession']}]))

    def test_love(self):
        self.assertFalse(validate(10, [{'events': ['mutual_love']}]))

    def test_entry(self):
        self.assertTrue(validate(2, [{'actors': [{'id': 'ALLY-04'}]}]))

    def test_partial_metadata_remains_optional(self):
        self.assertEqual(validate(1, [{}]), [])
        self.assertEqual(validate(1, []), [])

    def test_strict_requires_all_metadata(self):
        errors = validate(1, [{}], strict=True)
        self.assertEqual(len(errors), 3)
        for field in ('actors', 'events', 'reveals_parentage'):
            self.assertTrue(any(field in error for error in errors))
        self.assertEqual(validate(1, [{
            'actors': [], 'events': [], 'reveals_parentage': False,
        }], strict=True), [])
        self.assertIn('0: falta events', validate(10, [{
            'actors': [], 'event': 'mutual_love', 'reveals_parentage': False,
        }], strict=True))

    def test_episode_types_and_range(self):
        for episode in (True, False, None, '1', 1.0, [], {}, 0, -1, 16):
            with self.subTest(episode=episode):
                self.assertTrue(validate(episode, []))
        self.assertEqual(validate(15, []), [])
        self.assertTrue(validate(1, [], strict='yes'))

    def test_shots_and_shot_types(self):
        for shots in (None, True, 1, 'shots', b'shots', {}, {'events': []}):
            with self.subTest(shots=shots):
                self.assertTrue(validate(1, shots))
        for shot in (None, True, 1, 'shot', [], ()):
            with self.subTest(shot=shot):
                self.assertTrue(validate(1, [shot]))
        self.assertEqual(validate(1, (UserDict(),)), [])

    def test_actor_container_and_entry_types(self):
        for actors in (None, False, 2, 'Maeryn', {'id': 'VOC-003'}, ()):
            with self.subTest(actors=actors):
                self.assertTrue(validate(1, [{'actors': actors}]))
        for actor in (None, False, 2, [], {}, '', {'id': []}, {'name': False},
                      {'alias': {}}, {'id': 'Kaeryn', 'mode': []}):
            with self.subTest(actor=actor):
                self.assertTrue(validate(1, [{'actors': [actor]}]))

    def test_entry_aliases_and_names(self):
        groups = (
            (2, ('VOC-002', 'ALLY-01', 'Rhaiven', 'Pareja de Kaeryn')),
            (4, ('ALLY-02', 'Syrel Voss')),
            (5, ('ALLY-03', 'Draeven Korr')),
            (7, ('ALLY-04', 'Lysara Nym')),
            (3, ('ENEMY-01', 'Vaelrik Thorne')),
            (7, ('ENEMY-02', 'Serath Veyl')),
            (8, ('ENEMY-03', 'Mordren')),
        )
        for entry, aliases in groups:
            for alias in aliases:
                for actor in (alias, {'id': alias}, {'name': alias}, {'alias': alias}):
                    with self.subTest(entry=entry, actor=actor):
                        self.assertIn('0: aparición prematura',
                                      validate(entry - 1, [{'actors': [actor]}]))
                        self.assertNotIn('0: aparición prematura',
                                         validate(entry, [{'actors': [actor]}]))
        self.assertTrue(validate(1, [{'actors': ['  rHaIvEn  ']}]))

    def test_known_name_cannot_be_hidden_by_other_id(self):
        self.assertTrue(validate(1, [{'actors': [{'id': 'unknown', 'name': 'Rhaiven'}]}]))
        self.assertTrue(validate(1, [{'actors': [{'id': 'VOC-001', 'alias': 'Rhaiven'}]}]))
        self.assertTrue(validate(4, [{'actors': [{'id': 'unknown', 'name': 'Maeryn'}]}]))
        self.assertEqual(validate(2, [{'actors': [{'id': 'VOC-002', 'name': 'Rhaiven'}]}]), [])

    def test_unknown_names_do_not_invent_canon(self):
        self.assertEqual(validate(1, [{'actors': ['Soldados', {'name': 'Otro'}]}]), [])

    def test_maeryn_alias_modes(self):
        for identity in ('VOC-003', 'Maeryn', ' maeryn '):
            for field in ('id', 'name', 'alias'):
                for mode in ('memory', 'chronicle', 'narration'):
                    with self.subTest(identity=identity, field=field, mode=mode):
                        self.assertEqual(validate(4, [{'actors': [{field: identity, 'mode': mode}]}]), [])
                self.assertIn('0: Maeryn fallecida',
                              validate(4, [{'actors': [{field: identity, 'mode': 'present'}]}]))
                for mode in (None, [], {}, False, 'resurrected'):
                    self.assertTrue(validate(4, [{'actors': [{field: identity, 'mode': mode}]}]))
        self.assertIn('0: Maeryn fallecida', validate(4, [{'actors': ['Maeryn']}]))
        self.assertIn('0: Maeryn fallecida', validate(4, [{'actors': [{'name': 'Maeryn'}]}]))

    def test_actors_checked_before_same_shot_death(self):
        shot = {'actors': [{'name': 'Maeryn', 'mode': 'present'}], 'event': 'maeryn_death'}
        self.assertEqual(validate(3, [shot]), [])
        self.assertIn('1: Maeryn fallecida', validate(3, [shot, {'actors': ['Maeryn']}]))
        self.assertEqual(validate(3, [shot, {'actors': [{'name': 'Maeryn', 'mode': 'memory'}]}]), [])

    def test_invalid_death_does_not_change_confirmed_state(self):
        errors = validate(2, [{'event': 'maeryn_death'}, {'actors': ['Maeryn']}])
        self.assertEqual(errors, ['0: muerte fuera de continuidad'])
        self.assertEqual(validate(3, [{'events': ['maeryn_death', 'maeryn_death']}]),
                         ['0: muerte fuera de continuidad'])
        self.assertIn('Falta muerte de Maeryn', validate(3, []))

    def test_same_shot_events_in_order(self):
        self.assertEqual(validate(12, [{'events': ['rhaiven_poisoned', 'kaeryn_conscious_magic']}]), [])
        errors = validate(12, [{'events': ['kaeryn_conscious_magic', 'rhaiven_poisoned']}])
        self.assertIn('0: magia consciente prematura', errors)
        self.assertIn('Falta envenenamiento o despertar consciente', errors)
        # A later valid magic event may confirm awakening; the earlier one cannot.
        errors = validate(12, [{'events': [
            'kaeryn_conscious_magic', 'rhaiven_poisoned', 'kaeryn_conscious_magic',
        ]}])
        self.assertEqual(errors, ['0: magia consciente prematura'])

    def test_invalid_poison_does_not_unlock_magic(self):
        errors = validate(11, [{'events': ['rhaiven_poisoned', 'kaeryn_conscious_magic']}])
        self.assertEqual(errors, ['0: envenenamiento fuera de continuidad',
                                  '0: magia consciente prematura'])
        self.assertEqual(validate(12, [{'events': [
            'rhaiven_poisoned', 'rhaiven_poisoned', 'kaeryn_conscious_magic',
        ]}]), ['0: envenenamiento fuera de continuidad'])
        self.assertIn('Falta envenenamiento o despertar consciente', validate(12, []))
        self.assertEqual(validate(13, [{'event': 'kaeryn_conscious_magic'}]), [])

    def test_singular_event_uniform_and_after_list(self):
        self.assertEqual(validate(10, [{'event': 'mutual_love'}]), [])
        self.assertEqual(validate(12, [
            {'event': 'rhaiven_poisoned'}, {'event': 'kaeryn_conscious_magic'},
        ]), [])
        self.assertEqual(validate(12, [{'events': ['rhaiven_poisoned'],
                                       'event': 'kaeryn_conscious_magic'}]), [])
        errors = validate(12, [{'events': ['kaeryn_conscious_magic'], 'event': 'rhaiven_poisoned'}])
        self.assertIn('0: magia consciente prematura', errors)
        self.assertIn('Falta envenenamiento o despertar consciente', errors)

    def test_event_types_and_no_bypassed_checks(self):
        for value in (None, False, 2, 'mutual_love', {}, ()):
            with self.subTest(events=value):
                self.assertTrue(validate(1, [{'events': value}]))
        for value in (None, False, 2, [], {}, ''):
            with self.subTest(event=value):
                self.assertTrue(validate(1, [{'events': [value]}]))
                self.assertTrue(validate(1, [{'event': value}]))
        errors = validate(4, [{'events': None, 'actors': ['Maeryn'],
                               'event': 'formal_relationship', 'reveals_parentage': True}])
        self.assertIn('0: Maeryn fallecida', errors)
        self.assertIn('0: romance formal reservado a temporada 2', errors)
        self.assertIn('0: revelación prohibida', errors)
        self.assertIn('Falta enamoramiento mutuo', validate(10, [{'event': []}]))

    def test_romance_restricted_whole_season(self):
        for episode in range(1, 16):
            for event in ('romantic_confession', 'formal_relationship'):
                with self.subTest(episode=episode, event=event):
                    self.assertIn('0: romance formal reservado a temporada 2',
                                  validate(episode, [{'event': event}]))
        self.assertIn('0: enamoramiento prematuro', validate(9, [{'event': 'mutual_love'}]))
        self.assertEqual(validate(11, [{'event': 'mutual_love'}]), [])

    def test_parentage_boolean(self):
        self.assertTrue(validate(1, [{'reveals_parentage': True}]))
        for value in (None, 0, 1, 'false', [], {}):
            with self.subTest(value=value):
                self.assertTrue(validate(1, [{'reveals_parentage': value}]))

    def test_combat_mapping_and_fields(self):
        combat = dict(type='sword', action='ataque', reaction='bloqueo',
                      cost='fatiga', consequence='herida')
        for kind in ('sword', 'magic', 'mixed'):
            self.assertEqual(validate(1, [{'combat': dict(combat, type=kind)}]), [])
        for value in (None, False):
            self.assertEqual(validate(1, [{'combat': value}]), [])
        for value in (True, 0, 1, 'sword', [], {}):
            with self.subTest(combat=value):
                self.assertTrue(validate(1, [{'combat': value}]))
        for key in combat:
            incomplete = dict(combat)
            del incomplete[key]
            self.assertTrue(validate(1, [{'combat': incomplete}]))
            for value in (None, False, 1, [], {}, '', '   '):
                with self.subTest(key=key, value=value):
                    self.assertTrue(validate(1, [{'combat': dict(combat, **{key: value})}]))
        self.assertTrue(validate(1, [{'combat': dict(combat, type='other')}]))

    def test_fragment_omits_only_completion_checks(self):
        for episode in (3, 10, 12):
            self.assertEqual(validate(episode, [{}], require_milestones=False), [])
            self.assertTrue(validate(episode, [{}]))
        self.assertTrue(validate(12, [{'event': 'kaeryn_conscious_magic'}],
                                 require_milestones=False))
        self.assertTrue(validate(2, [{'event': 'maeryn_death'}], require_milestones=False))
        self.assertTrue(validate(9, [{'event': 'mutual_love'}], require_milestones=False))
        self.assertTrue(validate(4, [{'actors': ['Maeryn']}], require_milestones=False))
        self.assertTrue(validate(3, [{}], strict=True, require_milestones=False))
        self.assertTrue(validate(1, [], require_milestones=0))

    def test_input_not_mutated(self):
        shots = [{'actors': [{'id': 'VOC-002', 'name': 'Rhaiven'}],
                  'events': ['rhaiven_poisoned'], 'event': 'kaeryn_conscious_magic',
                  'reveals_parentage': False}]
        before = copy.deepcopy(shots)
        self.assertEqual(validate(12, shots, strict=True), [])
        self.assertEqual(shots, before)


if __name__ == '__main__':
    unittest.main()
