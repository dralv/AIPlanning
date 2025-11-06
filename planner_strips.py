from logging import warning
from unified_planning.io import PDDLReader, PDDLWriter
from unified_planning.shortcuts import *
from unified_planning.environment import get_environment
import os
import warnings

env = get_environment()
env.error_used_name = False
env.credits_stream = None
warnings.filterwarnings("ignore")

def parse_pddls(problem_path,domain_path ='./domain.pddl'):
    reader = PDDLReader()
    pddl_problem = reader.parse_problem(domain_path,problem_path)
    return pddl_problem

def save_plan(plan, out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        if plan is None:
            f.write("NO PLAN FOUND\n")
            return
        # For sequential plans, iterate through actions
        for i, action_instance in enumerate(plan.actions, start=1):
            # action_instance is a unified_planning.plans.ActionInstance
            # Convert to a readable string, e.g., "1: load-truck p1 t1 l1"
            name = action_instance.action.name
            params = [str(p) for p in action_instance.actual_parameters]
            f.write(f"{i}: {name} {' '.join(params)}\n")
    

problem_paths = ['problem1.pddl']

print(parse_pddls(problem_paths[0]))
problem = parse_pddls(problem_paths[0])

#pip install up-pyperplan
with OneshotPlanner(name="pyperplan") as planner:
    result = planner.solve(problem)
    prob_name = getattr(problem, 'name', 'problem')
    out_file = os.path.join("plans", f"{prob_name}_plan.txt")
    save_plan(result.plan, out_file)
    print(f"Plan saved to: {out_file}")
