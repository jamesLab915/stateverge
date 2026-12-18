import tempfile
import unittest
from pathlib import Path
from stateverge_super_agent.core.operations import Store, CAP, TTL
from stateverge_super_agent.core.bridge import invoke, TOOLS
from stateverge_super_agent.core.local_executor import execute, overview, model_gate


class Operations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = 1000
        self.path = Path(tmp.name)/'test.sqlite'
        self.q = self.connect()
        self.q.register('pro',CAP.values(),simulated=True)
        self.q.register('air',['inventory'],simulated=True)

    def connect(self):
        q = Store(self.path,lambda:self.now)
        self.addCleanup(q.db.close)
        return q

    def test_permissions(self):
        self.assertEqual(len(TOOLS),11)
        args = dict(kind='inventory',request_id='test')
        with self.assertRaises(PermissionError):
            invoke(self.q,'submit_task',args)
        for extra in [dict(path='/'),dict(kind='publish'),dict(priority=True),dict(request_id='../')]:
            with self.assertRaises(ValueError):
                invoke(self.q,'submit_task',args|extra,True)
        self.assertFalse(self.q.jobs())

    def test_idempotent(self):
        job = self.q.submit('inventory','local','one')
        self.assertEqual(job,self.connect().submit('inventory','local','one'))
        with self.assertRaises(ValueError):
            self.q.submit('review','local','one')
        with self.assertRaises(PermissionError):
            invoke(self.q,'cancel_task',{'job_id':job},True)

    def test_lease(self):
        q = self.q
        j = q.submit('inventory','local','test',timeout=5)
        old = q.claim('air')
        q.checkpoint(old,20)
        self.now += 6
        second = self.connect()
        self.assertIsNone(second.claim('pro'))
        self.assertEqual(q.get(j)['state'],'RETRYING')
        self.now += 3
        new = second.claim('pro')
        self.assertEqual(new['progress'],20)
        with self.assertRaises(PermissionError):
            q.finish(old,{})
        second.finish(new,{'ok':True})
        self.assertTrue(q.get(j,True)['result']['ok'])
        q.control('rollback',j)

    def test_devices(self):
        q = self.q
        j = q.submit('review','local','example',timeout=200,retries=0)
        self.assertIsNone(q.claim('air'))
        q.claim('pro')
        self.now += TTL+1
        self.assertIsNone(q.claim('pro'))
        self.assertEqual(q.get(j)['state'],'FAILED')
        self.assertIn('DEVICE_OFFLINE',overview(q)['alerts'])
        self.assertTrue(any(r['kind']=='repair_plan' for r in q.jobs()))
        q.register('pro',['git'],simulated=True)
        self.assertTrue(any(r['online'] for r in q.device_status()))

    def test_dependencies(self):
        q = self.q
        a = q.submit('inventory','local','a',priority=90)
        b = q.submit('inventory','local','b',deps=[a],priority=99)
        q.submit('inventory','local','c',priority=1)
        r = q.claim('air')
        self.assertEqual(r['id'],a)
        self.assertIsNone(self.connect().claim('air'))
        self.assertEqual(q.get(b)['state'],'BLOCKED')
        q.finish(r,{'ok':True})
        self.assertEqual(q.claim('air')['id'],b)

    def test_emergency(self):
        self.q.register('pro',CAP.values())
        self.q.register('air',['inventory'])
        q = self.q
        j = q.submit('inventory','mcp','x')
        row = q.claim('pro')
        q.control('stop')
        self.assertIsNone(q.claim('air'))
        with self.assertRaises(PermissionError):
            q.finish(row,{})
        q.control('resume')
        self.assertEqual(q.claim('air')['id'],j)
        invoke(q,'cancel_task',dict(job_id=j),True)
        self.assertEqual(q.get(j)['state'],'CANCELLED')

    def test_request(self):
        self.q.register('pro',CAP.values())
        self.q.register('air',['inventory'])
        q = self.q
        j = q.submit('review','mcp','task')
        invoke(q,'request_approval',dict(job_id=j),True)
        self.assertIsNone(q.claim('pro'))
        q.control('approve',j)
        self.assertEqual(q.claim('pro')['id'],j)

    def test_gates(self):
        q = self.q
        j = q.submit('diagnose','local','plan')
        for n in [0,1]:
            self.assertFalse(model_gate(q,j,'external',n))
        self.assertEqual(overview(q)['models']['calls'],0)
        result = execute(q,q.claim('pro'))
        self.assertEqual(result['state'],'COMPLETED')
        self.assertGreaterEqual(len(result['result']['children']),4)
        self.assertTrue(any(r['state']=='WAITING_APPROVAL' for r in q.jobs()))

    def test_restore(self):
        from scripts.ops.recover_queue import restore
        from stateverge_super_agent.core.operations import open_store
        source = self.path.parent/'source'
        target = self.path.parent/'restore'
        q = open_store(source)
        self.addCleanup(q.db.close)
        j = q.submit('inventory','local','fixture')
        with self.assertRaises(RuntimeError):
            restore(source,target)
        q.control('stop')
        self.assertEqual(len(restore(source,target)),64)
        with self.assertRaises(FileExistsError):
            restore(source,target)
        copy = open_store(target)
        self.addCleanup(copy.db.close)
        self.assertTrue(copy.stopped())
        self.assertEqual(q.get(j),copy.get(j))
