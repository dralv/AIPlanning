"""
Graphplan Planner with PDDL Support using Multiple Python Libraries
Libraries used:
- pddl: PDDL parsing
- unified-planning: Planning framework
- networkx: Graph operations
- tarski: First-order logic and PDDL
"""

import sys
import os
from collections import defaultdict
from itertools import combinations, product
from typing import Set, List, Tuple, Optional, Dict
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

print("Installing required libraries...")
print("Run: pip install pddl unified-planning tarski networkx")
print()

# Try multiple PDDL parsing libraries
PARSER_AVAILABLE = None

# Try tarski first (most comprehensive)
try:
    import tarski
    from tarski.io import PDDLReader
    from tarski.syntax import land, lor, neg
    from tarski.grounding import LPGroundingStrategy
    from tarski.grounding.naive import ground_problem_schemas_into_plain_operators
    PARSER_AVAILABLE = 'tarski'
    logger.info("✓ Using Tarski for PDDL parsing")
except ImportError:
    logger.warning("✗ Tarski not available")

# Try pddl library
if not PARSER_AVAILABLE:
    try:
        from pddl import parse_domain, parse_problem
        from pddl.core import Domain, Problem
        PARSER_AVAILABLE = 'pddl'
        logger.info("✓ Using pddl library for parsing")
    except ImportError:
        logger.warning("✗ pddl library not available")

# Try unified-planning
if not PARSER_AVAILABLE:
    try:
        from unified_planning.shortcuts import *
        from unified_planning.io import PDDLReader as UPPDDLReader
        PARSER_AVAILABLE = 'unified_planning'
        logger.info("✓ Using unified-planning for parsing")
    except ImportError:
        logger.warning("✗ unified-planning not available")

# NetworkX for graph operations
try:
    import networkx as nx
    NETWORKX_AVAILABLE = True
    logger.info("✓ NetworkX available for graph operations")
except ImportError:
    NETWORKX_AVAILABLE = False
    logger.warning("✗ NetworkX not available")

if not PARSER_AVAILABLE:
    logger.error("\n❌ No PDDL parser library available!")
    logger.error("Install at least one of:")
    logger.error("  pip install tarski")
    logger.error("  pip install pddl")
    logger.error("  pip install unified-planning")
    sys.exit(1)

print()


class Action:
    """Represents a grounded planning action"""
    def __init__(self, name: str, preconditions: Set[str], 
                 add_effects: Set[str], delete_effects: Set[str]):
        self.name = name
        self.preconditions = set(preconditions)
        self.add_effects = set(add_effects)
        self.delete_effects = set(delete_effects)
    
    def __repr__(self):
        return self.name
    
    def __eq__(self, other):
        return isinstance(other, Action) and self.name == other.name
    
    def __hash__(self):
        return hash(self.name)


class TarskiPDDLParser:
    """PDDL Parser using Tarski library"""
    
    def __init__(self, domain_file: str, problem_file: str):
        self.domain_file = domain_file
        self.problem_file = problem_file
        self.reader = PDDLReader(raise_on_error=True)
        self.reader.parse_domain(domain_file)
        self.problem = self.reader.parse_instance(problem_file)
        self.lang = self.problem.language
        
    def get_initial_state(self) -> Set[str]:
        """Extract initial state as set of ground atoms"""
        initial = set()
        for atom in self.problem.init.as_atoms():
            initial.add(str(atom))
        return initial
    
    def get_goal_state(self) -> Set[str]:
        """Extract goal state as set of ground atoms"""
        goals = set()
        goal_formula = self.problem.goal
        
        # Handle different goal formats
        if hasattr(goal_formula, 'subformulas'):
            for subformula in goal_formula.subformulas:
                goals.add(str(subformula))
        else:
            goals.add(str(goal_formula))
        
        return goals
    
    def ground_actions(self) -> List[Action]:
        """Ground all actions using Tarski's grounder"""
        logger.info("Grounding actions with Tarski...")
        
        # Use Tarski's grounding
        grounded_actions = []
        
        try:
            # Ground using Tarski's naive grounder
            grounded_ops = ground_problem_schemas_into_plain_operators(self.problem)
            
            for op in grounded_ops:
                name = str(op)
                
                # Extract preconditions
                preconditions = set()
                if hasattr(op.precondition, 'subformulas'):
                    for pre in op.precondition.subformulas:
                        preconditions.add(str(pre))
                else:
                    preconditions.add(str(op.precondition))
                
                # Extract effects
                add_effects = set()
                delete_effects = set()
                
                for eff in op.effects:
                    atom_str = str(eff.atom)
                    if eff.is_add:
                        add_effects.add(atom_str)
                    else:
                        delete_effects.add(atom_str)
                
                action = Action(name, preconditions, add_effects, delete_effects)
                grounded_actions.append(action)
        
        except Exception as e:
            logger.warning(f"Tarski grounder failed: {e}")
            logger.info("Falling back to manual grounding...")
            grounded_actions = self._manual_ground_actions()
        
        return grounded_actions
    
    def _manual_ground_actions(self) -> List[Action]:
        """Manual action grounding fallback"""
        grounded = []
        
        # Get all objects
        objects = [str(obj) for obj in self.lang.constants()]
        
        for action_schema in self.problem.actions.values():
            params = list(action_schema.parameters)
            
            # Generate all parameter combinations
            for obj_combo in product(objects, repeat=len(params)):
                binding = dict(zip([str(p) for p in params], obj_combo))
                
                # Ground action with this binding
                name = f"{action_schema.name}({','.join(obj_combo)})"
                
                # Ground preconditions
                preconditions = self._ground_formula(action_schema.precondition, binding)
                
                # Ground effects
                add_effects = set()
                delete_effects = set()
                
                for eff in action_schema.effects:
                    atom_str = self._ground_atom(eff.atom, binding)
                    if eff.is_add:
                        add_effects.add(atom_str)
                    else:
                        delete_effects.add(atom_str)
                
                action = Action(name, preconditions, add_effects, delete_effects)
                grounded.append(action)
        
        return grounded
    
    def _ground_formula(self, formula, binding: Dict) -> Set[str]:
        """Ground a formula with variable bindings"""
        result = set()
        formula_str = str(formula)
        
        for var, obj in binding.items():
            formula_str = formula_str.replace(var, obj)
        
        result.add(formula_str)
        return result
    
    def _ground_atom(self, atom, binding: Dict) -> str:
        """Ground an atom with variable bindings"""
        atom_str = str(atom)
        for var, obj in binding.items():
            atom_str = atom_str.replace(var, obj)
        return atom_str


class SimplePDDLParser:
    """Fallback PDDL Parser using pddl library"""
    
    def __init__(self, domain_file: str, problem_file: str):
        self.domain = parse_domain(domain_file)
        self.problem = parse_problem(problem_file)
    
    def get_initial_state(self) -> Set[str]:
        """Extract initial state"""
        initial = set()
        for pred in self.problem.init:
            initial.add(str(pred))
        return initial
    
    def get_goal_state(self) -> Set[str]:
        """Extract goal state"""
        goals = set()
        goal = self.problem.goal
        
        if hasattr(goal, 'operands'):
            for operand in goal.operands:
                goals.add(str(operand))
        else:
            goals.add(str(goal))
        
        return goals
    
    def ground_actions(self) -> List[Action]:
        """Ground all actions manually"""
        logger.info("Grounding actions manually...")
        
        grounded = []
        objects = [str(obj.name) for obj in self.problem.objects]
        
        for action in self.domain.actions:
            params = [str(p.name) for p in action.parameters]
            
            for obj_combo in product(objects, repeat=len(params)):
                binding = dict(zip(params, obj_combo))
                
                name = f"{action.name}({','.join(obj_combo)})"
                
                # Ground preconditions
                preconditions = self._ground_formula(action.precondition, binding)
                
                # Ground effects
                add_effects = set()
                delete_effects = set()
                
                if hasattr(action.effect, 'operands'):
                    for eff in action.effect.operands:
                        if isinstance(eff, Not):
                            delete_effects.add(self._ground_atom(eff.argument, binding))
                        else:
                            add_effects.add(self._ground_atom(eff, binding))
                else:
                    add_effects.add(self._ground_atom(action.effect, binding))
                
                grounded.append(Action(name, preconditions, add_effects, delete_effects))
        
        return grounded
    
    def _ground_formula(self, formula, binding: Dict) -> Set[str]:
        """Ground formula with bindings"""
        result = set()
        
        if hasattr(formula, 'operands'):
            for operand in formula.operands:
                result.add(self._ground_atom(operand, binding))
        else:
            result.add(self._ground_atom(formula, binding))
        
        return result
    
    def _ground_atom(self, atom, binding: Dict) -> str:
        """Ground atom with bindings"""
        atom_str = str(atom)
        for var, obj in binding.items():
            atom_str = atom_str.replace(f"?{var}", obj).replace(var, obj)
        return atom_str


class GraphplanSolver:
    """
    Graphplan algorithm implementation
    Features:
    - Level construction (proposition and action levels)
    - Mutex detection (inconsistent effects, interference, competing needs)
    - Regressive plan extraction (backward search)
    """
    
    def __init__(self, initial_state: Set[str], goal_state: Set[str], actions: List[Action]):
        self.initial_state = set(initial_state)
        self.goal_state = set(goal_state)
        self.actions = actions
        
        # Planning graph structures
        self.proposition_levels = []
        self.action_levels = []
        self.proposition_mutexes = []
        self.action_mutexes = []
        
        # NetworkX graph for visualization (if available)
        self.graph = nx.DiGraph() if NETWORKX_AVAILABLE else None
        
    def solve(self, max_levels: int = 20) -> Optional[List[Action]]:
        """
        Main Graphplan algorithm
        Returns: List of actions (plan) or None if no plan found
        """
        logger.info("="*70)
        logger.info("GRAPHPLAN SOLVER - Construção de Níveis e Extração Regressiva")
        logger.info("="*70)
        logger.info(f"Estado inicial: {len(self.initial_state)} proposições")
        logger.info(f"Meta: {sorted(self.goal_state)}")
        logger.info(f"Ações disponíveis: {len(self.actions)}")
        logger.info("")
        
        level = 0
        while level < max_levels:
            logger.info(f"{'='*70}")
            logger.info(f"NÍVEL {level}")
            logger.info(f"{'='*70}")
            
            # Expand graph by one level
            self._expand_graph()
            
            # Check if goal is reachable
            if level > 0 and self._goal_reachable(level):
                logger.info(f"\n✓ Meta alcançável no nível {level} (sem mutexes)")
                logger.info("Iniciando extração regressiva do plano...\n")
                
                plan = self._extract_plan(level)
                if plan is not None:
                    logger.info("\n" + "="*70)
                    logger.info("✓✓✓ PLANO ENCONTRADO! ✓✓✓")
                    logger.info("="*70)
                    return plan
                else:
                    logger.info("✗ Extração falhou, continuando expansão...")
            
            # Check for level-off
            if level > 0 and self._leveled_off(level):
                logger.info("\n" + "="*70)
                logger.info("✗ Grafo estabilizado sem solução (level-off)")
                logger.info("="*70)
                return None
            
            level += 1
        
        logger.info("\n" + "="*70)
        logger.info("✗ Limite de níveis atingido")
        logger.info("="*70)
        return None
    
    def _expand_graph(self):
        """Expand planning graph by one level"""
        level = len(self.proposition_levels)
        
        # Level 0: Initial state
        if level == 0:
            self.proposition_levels.append(self.initial_state.copy())
            self.proposition_mutexes.append(set())
            logger.info(f"Proposições P0: {len(self.proposition_levels[0])}")
            if len(self.initial_state) <= 10:
                logger.info(f"  {sorted(self.initial_state)}")
            return
        
        # Action level: Find applicable actions
        prev_props = self.proposition_levels[level - 1]
        applicable_actions = self._get_applicable_actions(prev_props)
        
        # Add no-op actions for persistence
        for prop in prev_props:
            noop = Action(f"NoOp({prop})", {prop}, {prop}, set())
            applicable_actions.add(noop)
        
        self.action_levels.append(applicable_actions)
        
        # Detect action mutexes
        action_mutexes = self._detect_action_mutexes(level - 1, applicable_actions)
        self.action_mutexes.append(action_mutexes)
        
        logger.info(f"Ações A{level-1}: {len(applicable_actions)} ações")
        logger.info(f"  Mutexes de ações: {len(action_mutexes)}")
        
        # Proposition level: Effects of actions
        new_props = set()
        for action in applicable_actions:
            new_props.update(action.add_effects)
        
        self.proposition_levels.append(new_props)
        
        # Detect proposition mutexes
        prop_mutexes = self._detect_proposition_mutexes(level)
        self.proposition_mutexes.append(prop_mutexes)
        
        logger.info(f"Proposições P{level}: {len(new_props)} proposições")
        logger.info(f"  Mutexes de proposições: {len(prop_mutexes)}")
        
        # Add to NetworkX graph if available
        if self.graph is not None:
            self._add_to_graph(level, applicable_actions, new_props)
    
    def _get_applicable_actions(self, propositions: Set[str]) -> Set[Action]:
        """Get actions whose preconditions are satisfied"""
        applicable = set()
        for action in self.actions:
            if action.preconditions.issubset(propositions):
                applicable.add(action)
        return applicable
    
    def _detect_action_mutexes(self, level: int, actions: Set[Action]) -> Set[Tuple[Action, Action]]:
        """
        Detect mutex relationships between actions
        Three types:
        1. Inconsistent effects: one deletes what the other adds
        2. Interference: one deletes precondition of the other
        3. Competing needs: preconditions are mutex
        """
        mutexes = set()
        
        for a1, a2 in combinations(actions, 2):
            # Type 1: Inconsistent effects
            if (a1.add_effects & a2.delete_effects) or (a2.add_effects & a1.delete_effects):
                mutexes.add((a1, a2))
                continue
            
            # Type 2: Interference
            if (a1.preconditions & a2.delete_effects) or (a2.preconditions & a1.delete_effects):
                mutexes.add((a1, a2))
                continue
            
            # Type 3: Competing needs
            if level >= 0:
                prop_mutexes = self.proposition_mutexes[level]
                for p1 in a1.preconditions:
                    for p2 in a2.preconditions:
                        if (p1, p2) in prop_mutexes or (p2, p1) in prop_mutexes:
                            mutexes.add((a1, a2))
                            break
                    else:
                        continue
                    break
        
        return mutexes
    
    def _detect_proposition_mutexes(self, level: int) -> Set[Tuple[str, str]]:
        """
        Detect mutex relationships between propositions
        Two propositions are mutex if all ways to achieve them are pairwise mutex
        """
        mutexes = set()
        props = self.proposition_levels[level]
        actions = self.action_levels[level - 1]
        action_mutexes = self.action_mutexes[level - 1]
        
        for p1, p2 in combinations(props, 2):
            # Find all actions that achieve each proposition
            achievers_p1 = {a for a in actions if p1 in a.add_effects}
            achievers_p2 = {a for a in actions if p2 in a.add_effects}
            
            if not achievers_p1 or not achievers_p2:
                continue
            
            # Check if all pairs are mutex
            all_mutex = True
            for a1 in achievers_p1:
                for a2 in achievers_p2:
                    if a1 == a2:  # Same action achieves both
                        all_mutex = False
                        break
                    if (a1, a2) not in action_mutexes and (a2, a1) not in action_mutexes:
                        all_mutex = False
                        break
                if not all_mutex:
                    break
            
            if all_mutex:
                mutexes.add((p1, p2))
        
        return mutexes
    
    def _goal_reachable(self, level: int) -> bool:
        """Check if goal is reachable at given level without mutexes"""
        props = self.proposition_levels[level]
        
        # All goal propositions must be present
        if not self.goal_state.issubset(props):
            return False
        
        # No pair of goal propositions can be mutex
        mutexes = self.proposition_mutexes[level]
        for g1, g2 in combinations(self.goal_state, 2):
            if (g1, g2) in mutexes or (g2, g1) in mutexes:
                return False
        
        return True
    
    def _leveled_off(self, level: int) -> bool:
        """Check if graph has leveled off (no new propositions or mutex changes)"""
        if level < 2:
            return False
        
        # Check if propositions are the same
        if self.proposition_levels[level] != self.proposition_levels[level - 1]:
            return False
        
        # Check if mutexes are the same
        if self.proposition_mutexes[level] != self.proposition_mutexes[level - 1]:
            return False
        
        return True
    
    def _extract_plan(self, level: int) -> Optional[List[Action]]:
        """
        Extract plan using backward search from goal
        Regressive search: start from goal, work backwards to initial state
        """
        logger.info("="*70)
        logger.info("EXTRAÇÃO REGRESSIVA DO PLANO")
        logger.info("="*70)
        return self._search_plan(self.goal_state, level, [])
    
    def _search_plan(self, goals: Set[str], level: int, plan: List[Action]) -> Optional[List[Action]]:
        """
        Recursive backward search for plan
        Args:
            goals: Current goals to achieve
            level: Current level in planning graph
            plan: Accumulated plan (in reverse order)
        """
        logger.info(f"Nível {level}: Buscando ações para {len(goals)} metas")
        if len(goals) <= 5:
            logger.info(f"  Metas: {sorted(goals)}")
        
        # Base case: reached initial state
        if level == 0:
            if goals.issubset(self.initial_state):
                logger.info("✓ Estado inicial alcançado!")
                return list(reversed(plan))
            else:
                logger.info("✗ Metas não satisfeitas no estado inicial")
                return None
        
        # Find non-mutex action set that achieves goals
        actions = self.action_levels[level - 1]
        action_mutexes = self.action_mutexes[level - 1]
        
        # Try to find a valid action combination
        for action_set in self._find_action_combinations(goals, actions, action_mutexes):
            # Compute new goals (preconditions of selected actions)
            new_goals = set()
            for action in action_set:
                new_goals.update(action.preconditions)
            
            # Filter out no-ops for display
            real_actions = [a for a in action_set if not a.name.startswith("NoOp")]
            if real_actions:
                logger.info(f"  Tentando: {[a.name for a in real_actions]}")
            
            # Recursive search
            new_plan = plan + real_actions
            result = self._search_plan(new_goals, level - 1, new_plan)
            if result is not None:
                return result
        
        logger.info(f"  ✗ Nenhuma combinação válida encontrada")
        return None
    
    def _find_action_combinations(self, goals: Set[str], actions: Set[Action], 
                                  mutexes: Set[Tuple[Action, Action]]):
        """
        Find all valid combinations of actions that achieve goals without mutexes
        Uses backtracking to generate combinations
        """
        # Get actions that achieve each goal
        achievers = defaultdict(set)
        for goal in goals:
            for action in actions:
                if goal in action.add_effects:
                    achievers[goal].add(action)
        
        # Check if all goals have achievers
        for goal in goals:
            if not achievers[goal]:
                return  # No achievers for this goal
        
        # Generate combinations using backtracking
        def backtrack(remaining_goals: List[str], current_actions: List[Action]):
            if not remaining_goals:
                yield current_actions
                return
            
            goal = remaining_goals[0]
            for action in achievers[goal]:
                # Check if action is mutex with any current action
                valid = True
                for existing in current_actions:
                    if (action, existing) in mutexes or (existing, action) in mutexes:
                        valid = False
                        break
                
                if valid:
                    yield from backtrack(remaining_goals[1:], current_actions + [action])
        
        yield from backtrack(list(goals), [])
    
    def _add_to_graph(self, level: int, actions: Set[Action], props: Set[str]):
        """Add level to NetworkX graph for visualization"""
        if self.graph is None:
            return
        
        # Add action nodes
        for action in actions:
            if not action.name.startswith("NoOp"):
                self.graph.add_node(f"A{level-1}_{action.name}", 
                                   level=level-1, type='action', label=action.name)
        
        # Add proposition nodes
        for prop in props:
            self.graph.add_node(f"P{level}_{prop}", 
                               level=level, type='proposition', label=prop)
    
    def export_graph(self, filename: str = "planning_graph.gexf"):
        """Export planning graph to file (requires NetworkX)"""
        if self.graph is not None and NETWORKX_AVAILABLE:
            nx.write_gexf(self.graph, filename)
            logger.info(f"✓ Grafo exportado para {filename}")


def main(domain_file: str, problem_file: str):
    """Main function to run Graphplan with PDDL files"""
    logger.info("="*70)
    logger.info("GRAPHPLAN PLANNER - PDDL")
    logger.info("="*70)
    logger.info(f"Domain: {domain_file}")
    logger.info(f"Problem: {problem_file}")
    logger.info(f"Parser: {PARSER_AVAILABLE}")
    logger.info("="*70)
    logger.info("")
    
    # Parse PDDL files
    try:
        if PARSER_AVAILABLE == 'tarski':
            parser = TarskiPDDLParser(domain_file, problem_file)
        else:
            parser = SimplePDDLParser(domain_file, problem_file)
        
        initial_state = parser.get_initial_state()
        goal_state = parser.get_goal_state()
        actions = parser.ground_actions()
        
        logger.info(f"✓ Parsing completo")
        logger.info(f"  Estado inicial: {len(initial_state)} fatos")
        logger.info(f"  Meta: {len(goal_state)} fatos")
        logger.info(f"  Ações groundadas: {len(actions)}")
        logger.info("")
        
    except Exception as e:
        logger.error(f"❌ Erro ao parsear PDDL: {e}")
        import traceback
        traceback.print_exc()
        return None
    
    # Solve with Graphplan
    solver = GraphplanSolver(initial_state, goal_state, actions)
    plan = solver.solve()
    
    # Display result
    logger.info("\n" + "="*70)
    if plan:
        logger.info("PLANO FINAL")
        logger.info("="*70)
        for i, action in enumerate(plan, 1):
            logger.info(f"{i}. {action.name}")
        logger.info("="*70)
        logger.info(f"Comprimento do plano: {len(plan)} ações")
    else:
        logger.info("NENHUM PLANO ENCONTRADO")
        logger.info("="*70)
    
    # Export graph if NetworkX is available
    if NETWORKX_AVAILABLE:
        solver.export_graph("planning_graph.gexf")
    
    return plan


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Uso: python graphplan_pddl.py <domain.pddl> <problem.pddl>")
        print("\nExemplo:")
        print("  python graphplan_pddl.py blocks_domain.pddl blocks_problem.pddl")
        print("\nBibliotecas necessárias:")
        print("  pip install tarski")
        print("  pip install pddl")
        print("  pip install unified-planning")
        print("  pip install networkx")
        sys.exit(1)
    
    domain_file = sys.argv[1]
    problem_file = sys.argv[2]
    
    if not os.path.exists(domain_file):
        logger.error(f"❌ Arquivo não encontrado: {domain_file}")
        sys.exit(1)
    
    if not os.path.exists(problem_file):
        logger.error(f"❌ Arquivo não encontrado: {problem_file}")
        sys.exit(1)
    
    main(domain_file, problem_file)