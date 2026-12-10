import unittest
from agent import rank_models, run_agent
from unittest.mock import patch, Mock

def model(i, price, latency, success):
    return dict(model_id=i, provider_name='OpenAI',model_name=str(i),cost_per_million_tokens=price,
                attempts=10,avg_tokens=100,avg_latency_ms=latency,success_rate=success)

class AgentTests(unittest.TestCase):
    def test_goals(self):
        models=[model(1,.1,900,.9),model(2,2,100,.9)]
        self.assertEqual(rank_models(models,'cheap',4)[0][0]['model_id'],1)
        self.assertEqual(rank_models(models,'fast',4)[0][0]['model_id'],2)
    def test_reliability(self):
        self.assertEqual(rank_models([model(1,1,100,.2),model(2,1,100,1)],'reliable',4)[0][0]['model_id'],2)
    def test_fallback(self):
        with patch('agent.history',return_value=[model(1,1,100,1),model(2,2,200,1)]), patch('agent.invoke',side_effect=[('',0,503),('ok',10,200)]), patch('agent.log_attempt') as log:
            self.assertTrue(run_agent(Mock(),'hello','balanced',True))
            self.assertEqual(log.call_count,2)
    def test_empty(self):
        self.assertEqual(rank_models([],'balanced',1),[])
    def test_forced_demo_fallback(self):
        with patch('agent.history',return_value=[model(1,1,100,1),model(2,2,200,1)]), patch('agent.invoke') as invoke, patch('agent.log_attempt') as log, patch('agent.time.sleep'):
            self.assertTrue(run_agent(Mock(),'hello','balanced',True,emit=lambda _:None,force_failure=True))
            invoke.assert_not_called()
            self.assertEqual([c.args[-1] for c in log.call_args_list],[503,200])
    def test_forced_live_rejected(self):
        with self.assertRaises(ValueError):
            run_agent(Mock(),'hello','balanced',False,force_failure=True)
    def test_benchmark_single_model(self):
        with patch('agent.history',return_value=[model(1,1,100,1),model(2,2,200,1)]), patch('agent.invoke',return_value=('',0,503)) as invoke, patch('agent.log_attempt'):
            self.assertFalse(run_agent(Mock(),'hello','balanced',True,emit=lambda _:None,model_name='2'))
            self.assertEqual(invoke.call_count,1)
            self.assertEqual(invoke.call_args.args[0]['model_id'],2)
if __name__=='__main__': unittest.main()
