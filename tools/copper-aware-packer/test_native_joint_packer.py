import unittest
from native_joint_packer import intersects,union,solve_pair,solve_many,hits_grid
import numpy as np

def c(ref,side,parts,pad,score=0):
 return {'ref':ref,'side':side,'parts':parts,'box':union(parts).tolist(),'pads':{'1':pad},'score':score,'xy':pad,'rotation':0}
class TestPacking(unittest.TestCase):
 def test_guard_exact(self):
  self.assertTrue(intersects([0,0,1,1],[1.05,0,2,1]));self.assertFalse(intersects([0,0,1,1],[1.11,0,2,1]))
 def test_pair_cannot_collide(self):
  a=c('A','F',[[0,0,1,1]],[.5,.5]);b=c('B','F',[[.5,.5,1.5,1.5]],[1,1]); self.assertEqual(solve_pair([a],[b],'1','1',3)['status'],'no_pair_in_screened_domain')
 def test_nonconvex_free_corner(self):
  a=c('A','F',[[0,0,1,1],[2,2,3,3]],[.5,.5]);b=c('B','F',[[1.25,1.25,1.75,1.75]],[1.5,1.5]); self.assertTrue(intersects(a['box'],b['box']));self.assertEqual(solve_pair([a],[b],'1','1',3)['status'],'solution')
 def test_no_distant_peer(self):
  a=c('A','F',[[0,0,1,1]],[.5,.5]);b=c('B','B',[[5,5,6,6]],[5.5,5.5]);self.assertEqual(solve_pair([a],[b],'1','1',3)['status'],'no_pair_in_screened_domain')
 def test_empty_domain_not_false_solution(self):
  self.assertEqual(solve_pair([],[],'1','1',3)['selected'],[])
 def test_joint_solver_chooses_non_greedy(self):
  a0=c('A','F',[[0,0,1,1]],[.5,.5],0);a1=c('A','F',[[2,0,3,1]],[2.5,.5],2);b=c('B','F',[[.5,0,1.5,1]],[1,.5],0)
  r=solve_many({'A':[a0,a1],'B':[b]},[],width=8);self.assertEqual(r['status'],'joint_solution');self.assertIn(a1,r['selected'])
 def test_joint_solver_pair_bound(self):
  a=c('A','F',[[0,0,1,1]],[.5,.5]);b=c('B','B',[[9,0,10,1]],[9.5,.5]);r=solve_many({'A':[a],'B':[b]},[['A','B','1','1',2]],width=8);self.assertEqual(r['status'],'bounded_no_joint_solution')
if __name__=='__main__':unittest.main()
