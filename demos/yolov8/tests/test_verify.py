import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('pipeline_run', Path(__file__).resolve().parents[1] / 'runner.py')
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


class VerificationTests(unittest.TestCase):
    def test_output_directory_reaches_decode_parser(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'card output'
            for option in (['--output', str(output)], ['--output=' + str(output)]):
                with self.subTest(option=option), patch('sys.stdout', new_callable=io.StringIO) as captured:
                    code = pipeline.main(['--bmodel', 'example.bmodel', '--mode', 'analysis',
                        '--device', '3', '--steps', '2', '--input', 'example.mp4',
                        '--warmup', '0', '--duration', '300', '--window', '10', '--dry-run'] + option)
                self.assertEqual(code, 0)
                command = json.loads(captured.getvalue())['example']
                self.assertIn('--output=' + str((output / 'stream_00').resolve()), command)
                self.assertIn('--output_buffer=baseline', command)
                self.assertFalse(output.exists())

    def test_event_interval_requires_class_and_reaches_native_worker(self):
        args = ['--bmodel', 'example.bmodel', '--input', 'example.mp4', '--dry-run']
        for extra in (['--event-interval', '2'],
                      ['--snapshot-class', 'bus', '--event-interval', '0'],
                      ['--snapshot-class', 'bus', '--event-interval', 'nan']):
            with self.subTest(extra=extra), patch('sys.stderr', new_callable=io.StringIO), self.assertRaises(SystemExit):
                pipeline.main(args + extra)
        with patch('sys.stdout', new_callable=io.StringIO) as out:
            self.assertEqual(pipeline.main(args + ['--snapshot-class', 'bus', '--event-interval', '2']), 0)
        self.assertIn('--event_interval=2.0', json.loads(out.getvalue())['example'])

    def test_periodic_event_artifacts_match_the_frame_and_interval(self):
        with tempfile.TemporaryDirectory() as tmp:
            stream = Path(tmp)
            directory = stream / 'events'
            directory.mkdir()
            worker = {'event_count': 0, 'event_interval_s': 2}
            options = SimpleNamespace(event_interval=2, snapshot_class='bus')
            pipeline.verify_event_files(stream, [], worker, options)
            frame_files = []
            for frame, captured in [(0, 7.0), (51, 9.2)]:
                name = f'frame-{frame:012}'
                event = {'frame': frame, 'class': 'bus', 'score': 0.75, 'captured_monotonic_s': captured,
                         'image': name + '.jpg', 'roi': name + '-roi.jpg'}
                for f in ('image', 'roi'):
                    (directory / event[f]).write_bytes(bytes.fromhex('ff d8 ff d9'))
                index = directory / (name + '.json')
                index.write_text(json.dumps(event))
                frame_files.append((frame, 'events/' + index.name))
            worker['event_count'] = 2
            pipeline.verify_event_files(stream, frame_files, worker, options)
            event['captured_monotonic_s'] = 7.5
            index.write_text(json.dumps(event))
            with self.assertRaisesRegex(ValueError, 'interval'):
                pipeline.verify_event_files(stream, frame_files, worker, options)
            event['captured_monotonic_s'] = 9.2
            index.write_text(json.dumps(event))
            crop = directory / event['roi']
            complete = bytes.fromhex('ff d8 ff d9')
            for padding in range(8):
                crop.write_bytes(complete + bytes(padding))
                pipeline.verify_event_files(stream, frame_files, worker, options)
            for invalid in (complete + bytes(8), complete + b'X', bytes.fromhex('ff d8 00')):
                crop.write_bytes(invalid)
                with self.assertRaisesRegex(ValueError, 'Incomplete event JPEG'):
                    pipeline.verify_event_files(stream, frame_files, worker, options)
            index.unlink()
            with self.assertRaisesRegex(ValueError, 'Missing or extra'):
                pipeline.verify_event_files(stream, frame_files, worker, options)

    def test_measurement_records_low_fps_but_rejects_bad_cleanup(self):
        for code, expected in [(0, 'measured'), (-9, 'error')]:
            result = {'status': 'fps_fail', 'fps_status': 'fps_fail', 'exit_codes_after_cleanup': [code]}
            pipeline.evaluate_result(result, [{'ok': True, 'max_schedule_lateness_ms': 60000}], 1, True, 1000)
            self.assertEqual(result['status'], expected)
            self.assertEqual(result['fps_status'], 'not_evaluated')

    def test_acceptance_remains_opt_in(self):
        result = {'status': 'fps_fail', 'fps_status': 'fps_fail', 'exit_codes_after_cleanup': [0]}
        pipeline.evaluate_result(result, [{'ok': True, 'max_schedule_lateness_ms': 60000}], 1, False, 1000)
        self.assertEqual(result['status'], 'fail')

    def test_measurement_at_source_rate_below_default_acceptance_threshold(self):
        options = ['--input', 'clip.mp4', '--bmodel', 'example.bmodel', '--target-fps', '24', '--dry-run']
        with patch('sys.stdout', new_callable=io.StringIO) as out:
            self.assertEqual(pipeline.main(options), 0)
        self.assertIn('--fps=24.0', json.loads(out.getvalue())['example'])
        with patch('sys.stderr', new_callable=io.StringIO), self.assertRaises(SystemExit):
            pipeline.main(options + ['--acceptance'])
        result = {'status': 'measured', 'exit_codes_after_cleanup': [0]}
        pipeline.evaluate_result(result, [{'ok': False}], 1, True, 1000)
        self.assertEqual(result['status'], 'error')

    def check(self, encoded=2, frames=(0, 1), summary=True, mode='encode', buffer_mode=None, allocations=1,
              snapshot_class=None, playback_rate='24/1', target_fps=24):
        with tempfile.TemporaryDirectory() as tmp:
            stream = Path(tmp) / 'stream_00'
            stream.mkdir()
            if summary:
                (stream / 'worker_summary.json').write_text(json.dumps({'frames_analyzed': 2,
                    'frames_submitted': 2 if mode == 'encode' else 0, 'mode': mode,
                    'output_buffer': buffer_mode, 'host_output_allocations': allocations,
                    'device_output_allocations': allocations}))
            with (stream / 'detections.jsonl').open('w') as out:
                for frame in frames:
                    out.write(json.dumps({'frame': frame, 'completed_monotonic_s': 11 + frame,
                        'service_ms': 30, 'schedule_lateness_ms': 2, 'decode_ms': 5,
                        'analysis_ms': 10, 'inference_submit_ms': 0.1, 'inference_sync_ms': 2.8,
                        'input_release_ms': 0.02, 'output_transfer_ms': 3, 'cpu_postprocess_ms': 2,
                        'transfer_wait_ms': 1, 'draw_ms': 5 if mode == 'encode' else None,
                        'encode_submit_ms': 10 if mode == 'encode' else None}) + '\n')
            probe = json.dumps({'streams': [{'codec_name': 'h264', 'width': 1920,
                               'height': 1080, 'nb_read_frames': str(encoded), 'avg_frame_rate': playback_rate}]})
            with patch.object(pipeline.bench, 'capture', return_value=probe) as capture:
                result = pipeline.verify_outputs(Path(tmp), {'measure_start_monotonic': 10,
                    'measure_end_monotonic': 20}, SimpleNamespace(ffprobe='ffprobe', duration=10, warmup=5, mode=mode, snapshot_class=snapshot_class, target_fps=target_fps,
                        **({'output_buffer': buffer_mode} if buffer_mode else {})))[0]
                if mode == 'analysis':
                    capture.assert_not_called()
                return result

    def test_reuse_output_buffers_checked(self):
        result = self.check(mode='analysis', buffer_mode='reuse')
        self.assertTrue(result['ok'])
        self.assertEqual(result['buffer_management']['host_output_allocations'], 1)

    def test_reuse_rejects_repeated_allocations(self):
        self.assertFalse(self.check(mode='analysis', buffer_mode='reuse', allocations=2)['ok'])

    def test_missing_snapshot_metadata_fails_output_check(self):
        result = self.check(mode='analysis', snapshot_class='bus')
        self.assertFalse(result['ok'])
        self.assertIn('snapshot_saved', result['error'])

    def test_matching_outputs(self):
        result = self.check()
        self.assertTrue(result['ok'])
        self.assertEqual(result['verified_encoded_frames'], 2)
        self.assertEqual(result['service_p95_ms'], 30)

    def test_encoder_silently_loses_frame(self):
        self.assertFalse(self.check(encoded=1)['ok'])

    def test_encoded_playback_rate_checked_even_with_all_frames(self):
        for rate in ('12/1', '0/0', 'N/A'):
            with self.subTest(rate=rate):
                self.assertFalse(self.check(playback_rate=rate)['ok'])
        self.assertTrue(self.check(playback_rate='30000/1001', target_fps=29.97)['ok'])

    def test_missing_detection_frame(self):
        result = self.check(frames=(0, 2))
        self.assertFalse(result['ok'])
        self.assertIn('Missing or duplicate', result['error'])

    def test_unfinished_worker_never_passes(self):
        self.assertFalse(self.check(summary=False)['ok'])

    def test_analysis_without_video(self):
        result = self.check(mode='analysis')
        self.assertTrue(result['ok'])
        self.assertIsNone(result['verified_encoded_frames'])
        self.assertIsNone(result['mean_stage_ms']['encode_submit_ms'])
        self.assertEqual(result['mean_stage_ms']['analysis_ms'], 10)
        self.assertEqual(result['mean_stage_ms']['inference_submit_ms'], 0.1)
        self.assertEqual(result['mean_stage_ms']['inference_sync_ms'], 2.8)
        self.assertEqual(result['mean_stage_ms']['input_release_ms'], 0.02)
        self.assertEqual(result['mean_stage_ms']['output_transfer_ms'], 3)
        self.assertEqual(result['mean_stage_ms']['cpu_postprocess_ms'], 2)
        self.assertEqual(result['mean_stage_ms']['transfer_wait_ms'], 1)

    def test_analysis_missing_record_fails(self):
        self.assertFalse(self.check(mode='analysis', frames=(0,))['ok'])

    def test_analysis_unfinished_worker_fails(self):
        self.assertFalse(self.check(mode='analysis', summary=False)['ok'])

    def test_report_preserves_slow_window_and_unmeasured_encoder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            meta = {'arguments': {'min_fps': 24.5, 'device': 1, 'sources': ['video.mp4'],
                    'target_fps': 25, 'steps': [1], 'warmup': 30, 'duration': 120},
                    'pipeline_arguments': {'mode': 'analysis', 'bmodel': 'model.bmodel',
                    'max_lateness_ms': 1000}, 'model_sha256': 'test'}
            (root / 'config.json').write_text(json.dumps(meta))
            result = {'streams': 1, 'status': 'fail', 'measured_seconds': 120,
                      'windows': [{'seconds': 60, 'fps': [20]}, {'seconds': 60, 'fps': [30]}],
                      'outputs': [{'stream': 'stream_00', 'ok': True, 'mean_stage_ms':
                          {'decode_ms': 10, 'analysis_ms': 20, 'encode_submit_ms': None}}]}
            (root / 'summary.json').write_text(json.dumps([result]))
            pipeline.write_report(root, {'status': 'failed'})
            import csv
            with (root / 'streams.csv').open(encoding='utf-8-sig', newline='') as file:
                row = next(csv.DictReader(file))
            self.assertEqual(float(row['average_fps']), 25)
            self.assertEqual(float(row['minimum_window_fps']), 20)
            self.assertEqual(row['below_threshold_windows'], '1')
            self.assertEqual(row['encode_submit_mean_ms'], '')
            self.assertEqual(row['output_transfer_mean_ms'], '')
            self.assertEqual(row['inference_submit_mean_ms'], '')
            self.assertEqual(row['inference_sync_mean_ms'], '')
            self.assertEqual(row['input_release_mean_ms'], '')
            self.assertEqual(row['transfer_wait_mean_ms'], '')
            self.assertIn('未达标', (root / 'report.md').read_text(encoding='utf-8'))
            meta['pipeline_arguments']['measure_only'] = True
            meta['arguments']['sources'] = ['/home/private-location/video.mp4']
            result['status'] = 'measured'
            (root / 'config.json').write_text(json.dumps(meta))
            (root / 'summary.json').write_text(json.dumps([result]))
            pipeline.write_report(root, {'status': 'completed'})
            text = (root / 'report.md').read_text(encoding='utf-8')
            self.assertIn('测量完成', text)
            self.assertNotIn('private-location', text)
            self.assertNotIn('未达标', text)
            with (root / 'streams.csv').open(encoding='utf-8-sig', newline='') as file:
                row = next(csv.DictReader(file))
            self.assertEqual(row['below_threshold_windows'], '')


if __name__ == '__main__':
    unittest.main()
