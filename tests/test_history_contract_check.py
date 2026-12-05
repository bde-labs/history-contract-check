import json
import subprocess
import sys
import unittest

R = '0x' + '11' * 32
H = '0x' + 'bb' * 32

def calldata(n):
    return '0x' + format(n, '064x')

def get(n, claim):
    return {'op': 'get', 'calldata': calldata(n), 'claim': claim}

def block(n, h=H):
    return {'op': 'block', 'number': n, 'parent_hash': h}

def history(events, activation=32):
    return {'contract': 'history_storage', 'activation_block': activation, 'events': events}

def beacon(events):
    return {'contract': 'beacon_roots', 'events': events}

class CheckerTests(unittest.TestCase):
    def run_cli(self, mode=None, data=None, path='-', extra=()):
        args = [sys.executable, '-B', '-m', 'history_contract_check']
        if mode is not None:
            args += [mode]
        if path is not None:
            args += [path]
        args += list(extra)
        return subprocess.run(args, input=data, text=True, capture_output=True)

    def run_data(self, mode, data, extra=()):
        return self.run_cli(mode, json.dumps(data), extra=extra)

    def sample(self, mode, name, extra=()):
        return self.run_cli(mode, path='samples/' + name + '.json', extra=extra)

    def valid(self, result):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, '', ''))

    def invalid(self, result):
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertTrue(result.stderr)

    def test_beacon_valid_vectors_pass(self):
        self.valid(self.sample('events', 'beacon-valid'))

    def test_beacon_fail_vectors_error(self):
        result = self.sample('events', 'beacon-fail')
        expected = [
            f'1 beacon-get error: expected root:{R}, got revert (slot 1198 holds root for timestamp 1710339335)',
            f'2 beacon-get error: expected revert, got root:{R} (timestamp 0 reverts)',
            f'3 beacon-get error: expected revert, got root:{R} (calldata length 31 != 32 bytes)',
            f'4 beacon-get error: expected revert, got root:{R} (calldata length 33 != 32 bytes)',
            f'5 beacon-get error: expected revert, got root:{R} (timestamp 1710347526 not stored in slot 1198)',
            f'7 beacon-get error: expected revert, got root:{R} (timestamp 1710339335 not stored in slot 1198)',
            f'8 beacon-get error: expected root:0x{"22"*32}, got root:{R} (slot 1198 holds root for timestamp 1710437627)',
        ]
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '\n'.join(expected) + '\n')

    def test_beacon_case_insensitive_and_empty_calldata_and_get_before_set(self):
        root = '0x' + 'ab' * 32
        events = [get(1, 'revert'), {'op':'get','calldata':'0x','claim':'revert'}, {'op':'set','timestamp':0,'root':root}, get(0,'revert'), {'op':'set','timestamp':1,'root':root}, get(1,'root:0x'+'AB'*32)]
        self.valid(self.run_data('events', beacon(events)))

    def test_beacon_empty_events_pass(self):
        self.valid(self.run_data('events', beacon([])))

    def test_history_window_20001_valid_and_failing_claims(self):
        self.valid(self.sample('events', 'history-window-valid'))
        events = [block(20001)] + [get(n, 'zero') for n in (11809, 20000, 20001, 20002, 0)] + [{'op':'get','calldata':'0x'+'00'*31,'claim':'zero'}]
        result = self.run_data('events', history(events, 1))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count('history-get error'), 6)

    def test_history_bootstrap_32_valid_and_failing_claims(self):
        self.valid(self.sample('events', 'history-bootstrap-valid'))
        result = self.sample('events', 'history-bootstrap-fail')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, f'1 history-get error: expected hash:{H}, got zero (block 31 stored in slot 31)\n2 history-get error: expected zero, got hash:{H} (block 30 in window [0, 31] but not stored)\n3 history-get error: expected revert, got zero (block 32 outside window [0, 31] at block 32)\n')

    def test_history_pre_activation_block_does_not_store(self):
        self.valid(self.run_data('events', history([block(31), block(32), get(30,'zero'), get(31,'hash:'+H)])))

    def test_history_sparse_jump_overwrite_safety(self):
        self.valid(self.run_data('events', history([block(1),block(8193),get(8191,'zero')], 1)))

    def test_config_valid_mainnet_all_keys_and_case_insensitive(self):
        self.valid(self.sample('config', 'config-valid'))
        self.valid(self.run_data('config', {'beacon_roots_address':'0x000f3df6d732807ef1319fb7b8bb8522d0beac02','system_address':'0x'+'F'*39+'E'}))

    def test_config_empty_object_passes(self):
        self.valid(self.run_data('config', {}))

    def test_config_swapped_addresses_error(self):
        result = self.sample('config', 'config-swapped')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, 'beacon_roots_address constants error: expected 0x000F3df6D732807Ef1319fB7B8bB8522d0Beac02, got 0x0000F90827F1C53a10cb7A02335B175320002935\nhistory_storage_address constants error: expected 0x0000F90827F1C53a10cb7A02335B175320002935, got 0x000F3df6D732807Ef1319fB7B8bB8522d0Beac02\n')

    def test_config_non_prime_8192_error_and_warning(self):
        result = self.sample('config', 'config-8192')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, 'history_buffer_length constants error: expected 8191, got 8192\nhistory_buffer_length constants warning: 8192 is not prime\n')
        result = self.sample('config', 'config-8192', ('--json',))
        self.assertEqual(result.stdout, '{"error_count": 1, "findings": [{"message": "expected 8191, got 8192", "rule_id": "constants", "severity": "error", "target": "history_buffer_length"}, {"message": "8192 is not prime", "rule_id": "constants", "severity": "warning", "target": "history_buffer_length"}], "mode": "config", "ok": false, "warning_count": 1}\n')
        for key, value, count in [('history_serve_window',8192,2),('history_buffer_length',8179,1),('blockhash_serve_window',255,1)]:
            result = self.run_data('config', {key:value})
            self.assertEqual(result.returncode, 1)
            self.assertEqual(len(result.stdout.splitlines()), count)

    def test_json_output_events_mode(self):
        for name, errors in [('beacon-valid',0),('beacon-fail',7)]:
            result = self.sample('events', name, ('--json',))
            data = json.loads(result.stdout)
            self.assertEqual(result.stdout, json.dumps(data, sort_keys=True)+'\n')
            self.assertEqual((data['mode'],data['contract'],data['ok'],data['error_count'],data['warning_count']), ('events','beacon_roots',errors == 0,errors,0))
            self.assertTrue(all(isinstance(f['target'],str) for f in data['findings']))

    def test_missing_cli_args_and_unreadable_file_exit_2(self):
        for result in (self.run_cli(path=None), self.run_cli('events',path=None), self.run_cli('events',extra=('--bogus',)), self.run_cli('events',path='samples/missing.json')):
            self.invalid(result)

    def test_malformed_json_duplicate_keys_nan_and_huge_int_exit_2(self):
        for raw in ('{', '{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}', '{"x":-Infinity}', '{"x":'+'9'*5000+'}'):
            result = self.run_cli('config', raw)
            self.invalid(result)
            self.assertTrue(result.stderr.startswith('error:'))

    def test_deeply_nested_json_exit_2(self):
        nested = '[' * 2000 + '0' + ']' * 2000
        for mode in ('events', 'config'):
            for extra in ((), ('--json',)):
                with self.subTest(mode=mode, extra=extra):
                    result = self.run_cli(mode, nested, extra=extra)
                    self.invalid(result)
                    self.assertTrue(result.stderr.startswith('error: '))
                    self.assertEqual(len(result.stderr.splitlines()), 1)

    def test_malformed_events_missing_keys_and_bad_hex_exit_2(self):
        s = {'op':'set','timestamp':1,'root':R}
        g = get(1,'revert')
        b = block(1)
        cases = [{}, {'contract':'beacon_roots'}, {'contract':'history_storage','events':[]}, dict(beacon([]),activation_block=1), dict(beacon([]),extra=1), beacon([dict(s,extra=1)]), beacon([{}])]
        for key in ('op','timestamp','root'):
            cases.append(beacon([{k:v for k,v in s.items() if k != key}]))
        for key in ('op','calldata','claim'):
            cases.append(beacon([{k:v for k,v in g.items() if k != key}]))
        for key in ('op','number','parent_hash'):
            cases.append(history([{k:v for k,v in b.items() if k != key}]))
        for value in ('0x'+'11'*31,'0x'+'11'*33,R+'\n','0X'+'11'*32):
            cases += [beacon([dict(s,root=value)]), history([dict(b,parent_hash=value)])]
        for value in ('0x1','0X00','0x00\n'):
            cases.append(beacon([dict(g,calldata=value)]))
        cases += [beacon([dict(g,claim='zero')]), beacon([dict(g,claim='revert\n')]), history([b,dict(g,claim='root:'+R)]), beacon([dict(s,timestamp=True)]), beacon([dict(s,timestamp=-1)]), beacon([dict(s,timestamp=2**256)]), history([dict(b,number=0)]), history([dict(b,number=2**256)]), history([],True), history([],0), history([],2**256), history([g]), history([b,b]), history([block(2),b])]
        for case in cases:
            with self.subTest(case=case): self.invalid(self.run_data('events',case))

    def test_malformed_config_exit_2(self):
        cases = [{'unknown':1}, [], {'system_address':'0x'+'ff'*19}, {'system_address':'0X'+'ff'*20}, {'system_address':'0x'+'ff'*20+'\n'}]
        cases += [{'history_buffer_length':v} for v in (True,0,-1,2**64)]
        for case in cases:
            with self.subTest(case=case): self.invalid(self.run_data('config',case))

    def test_atomic_exit_2_no_partial_stdout(self):
        self.invalid(self.run_data('events', beacon([get(1,'root:'+R), {'op':'set'}])))

if __name__ == '__main__':
    unittest.main()
