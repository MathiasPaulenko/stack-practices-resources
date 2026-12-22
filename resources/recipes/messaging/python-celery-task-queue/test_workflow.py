#!/usr/bin/env python3
"""
test_workflow.py — Verifies Celery app configuration, task retry settings,
sequential chains, parallel chords, and ignore_result behavior.
Can run in eager mode without a live Redis instance.
"""
import unittest
from celery import chain, chord, group

from celery_app import app
import tasks


class TestCeleryProductionHarness(unittest.TestCase):
    def setUp(self):
        # Configure eager mode for unit testing
        app.conf.update(
            task_always_eager=True,
            task_eager_propagates=True,
        )

    def test_configuration_reliability_flags(self):
        conf = app.conf
        self.assertTrue(conf.task_acks_late, "task_acks_late must be True for zero-loss failover")
        self.assertTrue(conf.task_reject_on_worker_lost, "task_reject_on_worker_lost must be True")
        self.assertEqual(conf.worker_prefetch_multiplier, 1, "worker_prefetch_multiplier must be 1 to prevent starvation")
        self.assertEqual(
            conf.broker_transport_options.get('visibility_timeout'),
            43200,
            "visibility_timeout must exceed task execution limits"
        )
        self.assertEqual(conf.task_soft_time_limit, 240)
        self.assertEqual(conf.task_time_limit, 300)
        self.assertIn('*', conf.task_annotations)
        self.assertEqual(conf.task_annotations['*']['max_retries'], 3)

    def test_task_ignore_result(self):
        # Verify ignore_result flag prevents result caching
        self.assertTrue(tasks.process_audit_log.ignore_result)
        res = tasks.process_audit_log.apply_async(args=([{'test': 'event'}],))
        self.assertIsNone(res.get())

    def test_task_send_email(self):
        res = tasks.send_email.apply_async(args=('test@example.com', 'Subject', 'Body'))
        data = res.get()
        self.assertEqual(data['status'], 'sent')
        self.assertEqual(data['to'], 'test@example.com')

    def test_sequential_chain_argument_piping(self):
        # generate_report -> send_report_email
        res = tasks.run_sequential_chain(report_id='chain-001')
        val = res.get()
        self.assertEqual(val['status'], 'sent')

    def test_parallel_chord_aggregation(self):
        requests = [
            {'type': 'sales', 'params': {'id': 'chord-s1'}},
            {'type': 'traffic', 'params': {'id': 'chord-t1'}},
            {'type': 'revenue', 'params': {'id': 'chord-r1'}},
        ]
        res = tasks.run_parallel_chord(requests)
        val = res.get()
        self.assertTrue(val['sent'])
        self.assertEqual(val['count'], 3)


if __name__ == '__main__':
    unittest.main()
