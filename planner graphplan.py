#pip install antlr4-python3-runtime
from planning_graph.planning_graph import PlanningGraph


planning_graph = PlanningGraph('domain.pddl', 
                               'problem1.pddl')

graph = planning_graph.create(max_num_of_levels=10)