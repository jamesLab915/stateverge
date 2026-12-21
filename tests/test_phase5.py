import tempfile, unittest
from pathlib import Path
from stateverge_super_agent.core import phase5 as p

class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name).resolve()/'phase5-sandbox'
        self.restart()
    def restart(self):
        if hasattr(self,'q'):self.q.db.close()
        self.q=p.connect(self.path)
        self.addCleanup(self.q.db.close)
        self.q.register('local-pro',['codex','git'])
    def call(self,n,**args):
        return p.dispatch(self.q,'operator','owner',n,args)
    def submit(self):
        return self.call('submit_task',kind='project_status',request_id='test')['id']
    def test_restart(self):
        j=self.submit()
        self.restart()
        self.assertEqual(j,self.submit())
        p.step(self.q)
        self.restart()
        p.step(self.q)
        r=self.call('get_task_result',job_id=j)
        self.assertEqual(r['state'],'COMPLETED',r)
        self.assertEqual(r['acceptance']['verdict'],'PASS')
    def test_stop(self):
        j=self.submit()
        self.call('pause_task',job_id=j)
        self.assertIsNone(p.step(self.q))
        self.call('resume_task',job_id=j)
        lease=self.q.claim('local-pro',j)
        self.call('emergency_stop')
        with self.assertRaises(PermissionError):self.q.finish(lease,{'late':True})
        self.restart()
        self.assertIsNone(p.step(self.q))
        with self.assertRaises(PermissionError):self.call('set_autonomous_mode',mode='MANUAL')
    def test_review(self):
        j=self.call('request_approval',risk='deploy',request_id='x')['job_id']
        for role in ('operator','reviewer','reader'):
            with self.assertRaises(PermissionError):p.dispatch(self.q,role,'owner','approve_task',dict(job_id=j))
        self.assertFalse(p.dispatch(self.q,'reviewer','other','approve_task',dict(job_id=j))['executed'])
        self.assertIsNone(p.step(self.q))
    def test_rpc(self):
        req=dict(jsonrpc='2.0',method='tools/list')
        names={t['name'] for t in p.rpc(self.q,req)['tools']}
        self.assertEqual(names,p.OPERATOR)
        for name,args in [('approve_task',{}),('submit_task',dict(kind='publish',request_id='x')),('review_changes',dict(path='/')),
                          ('write_ged_material',dict(name='../x.md',text='no')),
                          ('collect_ged_resource',dict(source_id='https://ged.com/'))]:
            self.assertTrue(p.rpc(self.q,dict(req,method='tools/call',params=dict(name=name,arguments=args)))['isError'])
    def test_auto(self):
        p.remember(self.q)
        self.call('set_project_goal',goal='verify_project',request_id='goal')
        self.call('set_autonomous_mode',mode='AUTONOMOUS')
        for _ in range(5):p.step(self.q)
        s=p.status(self.q)
        self.assertEqual(s['memory_versions'],5)
        self.assertEqual(s['queue'],{'COMPLETED':4})
        self.assertEqual([c['verdict'] for c in s['checks']],['PASS','PASS'])
    def test_cancel(self):
        j=self.submit()
        self.call('cancel_task',job_id=j)
        self.assertIsNone(p.step(self.q))
