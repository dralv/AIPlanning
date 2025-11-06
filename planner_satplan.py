"""
SATPLAN Planner with CNF Encoding and External SAT Solver
Implementa:
- Codificação CNF de problemas de planejamento
- Uso de SAT solvers externos (pycosat, python-sat, z3)
- Busca iterativa por planos de comprimento crescente
"""

import sys
import os
from typing import Set, List, Dict, Tuple, Optional
from collections import defaultdict
from itertools import product
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

print("="*70)
print("SATPLAN - Planejamento via SAT Solving")
print("="*70)
print("\nBibliotecas necessárias:")
print("  pip install tarski pddl python-sat pycosat z3-solver")
print("="*70)
print()

# Try to import SAT solvers
SAT_SOLVER = None

# Try python-sat (PySAT) - most comprehensive
try:
    from pysat.solvers import Glucose3, Minisat22, Lingeling
    from pysat.formula import CNF
    SAT_SOLVER = 'pysat'
    logger.info("✓ Usando python-sat (PySAT) como SAT solver")
except ImportError:
    logger.warning("✗ python-sat não disponível")

# Try pycosat
if not SAT_SOLVER:
    try:
        import pycosat
        SAT_SOLVER = 'pycosat'
        logger.info("✓ Usando pycosat como SAT solver")
    except ImportError:
        logger.warning("✗ pycosat não disponível")

# Try Z3
if not SAT_SOLVER:
    try:
        from z3 import Solver, Bool, sat, Or, And, Not
        SAT_SOLVER = 'z3'
        logger.info("✓ Usando Z3 como SAT solver")
    except ImportError:
        logger.warning("✗ Z3 não disponível")

if not SAT_SOLVER:
    logger.error("\n❌ Nenhum SAT solver disponível!")
    logger.error("Instale pelo menos um:")
    logger.error("  pip install python-sat")
    logger.error("  pip install pycosat")
    logger.error("  pip install z3-solver")
    sys.exit(1)

# PDDL Parser
PARSER_AVAILABLE = None

try:
    import tarski
    from tarski.io import PDDLReader
    from tarski.grounding import ground_problem_schemas_into_plain_operators
    PARSER_AVAILABLE = 'tarski'
    logger.info("✓ Usando Tarski para parsing PDDL")
except ImportError:
    logger.warning("✗ Tarski não disponível")

if not PARSER_AVAILABLE:
    try:
        from pddl import parse_domain, parse_problem
        from pddl.logic.base import Not as PDDLNot
        PARSER_AVAILABLE = 'pddl'
        logger.info("✓ Usando pddl library para parsing")
    except ImportError:
        logger.warning("✗ pddl library não disponível")

if not PARSER_AVAILABLE:
    logger.error("\n❌ Nenhum parser PDDL disponível!")
    logger.error("Instale: pip install tarski ou pip install pddl")
    sys.exit(1)

print()


class Action:
    """Representa uma ação groundada"""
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
    """Parser PDDL usando Tarski"""
    
    def __init__(self, domain_file: str, problem_file: str):
        self.reader = PDDLReader(raise_on_error=True)
        self.reader.parse_domain(domain_file)
        self.problem = self.reader.parse_instance(problem_file)
        self.lang = self.problem.language
        
    def get_initial_state(self) -> Set[str]:
        """Extrai estado inicial"""
        initial = set()
        for atom in self.problem.init.as_atoms():
            initial.add(str(atom))
        return initial
    
    def get_goal_state(self) -> Set[str]:
        """Extrai estado meta"""
        goals = set()
        goal_formula = self.problem.goal
        
        if hasattr(goal_formula, 'subformulas'):
            for subformula in goal_formula.subformulas:
                goals.add(str(subformula))
        else:
            goals.add(str(goal_formula))
        
        return goals
    
    def ground_actions(self) -> List[Action]:
        """Ground todas as ações"""
        logger.info("Grounding ações com Tarski...")
        
        grounded_actions = []
        
        try:
            grounded_ops = ground_problem_schemas_into_plain_operators(self.problem)
            
            for op in grounded_ops:
                name = str(op)
                
                preconditions = set()
                if hasattr(op.precondition, 'subformulas'):
                    for pre in op.precondition.subformulas:
                        preconditions.add(str(pre))
                elif str(op.precondition) != 'True':
                    preconditions.add(str(op.precondition))
                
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
            logger.warning(f"Tarski grounder falhou: {e}")
            grounded_actions = self._manual_ground()
        
        return grounded_actions
    
    def _manual_ground(self) -> List[Action]:
        """Grounding manual (fallback)"""
        grounded = []
        objects = [str(obj) for obj in self.lang.constants()]
        
        for action_schema in self.problem.actions.values():
            params = list(action_schema.parameters)
            
            for obj_combo in product(objects, repeat=len(params)):
                binding = dict(zip([str(p) for p in params], obj_combo))
                
                name = f"{action_schema.name}({','.join(obj_combo)})"
                
                preconditions = self._ground_formula(action_schema.precondition, binding)
                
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
        result = set()
        formula_str = str(formula)
        
        if formula_str == 'True':
            return result
        
        for var, obj in binding.items():
            formula_str = formula_str.replace(var, obj)
        
        result.add(formula_str)
        return result
    
    def _ground_atom(self, atom, binding: Dict) -> str:
        atom_str = str(atom)
        for var, obj in binding.items():
            atom_str = atom_str.replace(var, obj)
        return atom_str


class SimplePDDLParser:
    """Parser PDDL usando biblioteca pddl"""
    
    def __init__(self, domain_file: str, problem_file: str):
        self.domain = parse_domain(domain_file)
        self.problem = parse_problem(problem_file)
    
    def get_initial_state(self) -> Set[str]:
        initial = set()
        for pred in self.problem.init:
            initial.add(str(pred))
        return initial
    
    def get_goal_state(self) -> Set[str]:
        goals = set()
        goal = self.problem.goal
        
        if hasattr(goal, 'operands'):
            for operand in goal.operands:
                goals.add(str(operand))
        else:
            goals.add(str(goal))
        
        return goals
    
    def ground_actions(self) -> List[Action]:
        logger.info("Grounding ações manualmente...")
        
        grounded = []
        objects = [str(obj.name) for obj in self.problem.objects]
        
        for action in self.domain.actions:
            params = [str(p.name) for p in action.parameters]
            
            for obj_combo in product(objects, repeat=len(params)):
                binding = dict(zip(params, obj_combo))
                
                name = f"{action.name}({','.join(obj_combo)})"
                
                preconditions = self._ground_formula(action.precondition, binding)
                
                add_effects = set()
                delete_effects = set()
                
                if hasattr(action.effect, 'operands'):
                    for eff in action.effect.operands:
                        if isinstance(eff, PDDLNot):
                            delete_effects.add(self._ground_atom(eff.argument, binding))
                        else:
                            add_effects.add(self._ground_atom(eff, binding))
                else:
                    add_effects.add(self._ground_atom(action.effect, binding))
                
                grounded.append(Action(name, preconditions, add_effects, delete_effects))
        
        return grounded
    
    def _ground_formula(self, formula, binding: Dict) -> Set[str]:
        result = set()
        
        if hasattr(formula, 'operands'):
            for operand in formula.operands:
                result.add(self._ground_atom(operand, binding))
        else:
            result.add(self._ground_atom(formula, binding))
        
        return result
    
    def _ground_atom(self, atom, binding: Dict) -> str:
        atom_str = str(atom)
        for var, obj in binding.items():
            atom_str = atom_str.replace(f"?{var}", obj).replace(var, obj)
        return atom_str


class CNFEncoder:
    """
    Codificador CNF para problemas de planejamento
    Implementa a codificação clássica de Kautz & Selman
    """
    
    def __init__(self, initial_state: Set[str], goal_state: Set[str], 
                 actions: List[Action], propositions: Set[str]):
        self.initial_state = initial_state
        self.goal_state = goal_state
        self.actions = actions
        self.propositions = sorted(propositions)
        
        # Mapeamento de variáveis para inteiros
        self.var_to_int = {}
        self.int_to_var = {}
        self.next_var = 1
        
    def encode(self, horizon: int) -> Tuple[List[List[int]], Dict[int, str]]:
        """
        Codifica o problema de planejamento em CNF para um horizonte dado
        Retorna: (clauses, variable_mapping)
        """
        logger.info(f"\n{'='*70}")
        logger.info(f"CODIFICAÇÃO CNF - Horizonte {horizon}")
        logger.info(f"{'='*70}")
        
        clauses = []
        
        # 1. Estado inicial (t=0)
        logger.info("1. Codificando estado inicial...")
        clauses.extend(self._encode_initial_state())
        
        # 2. Estado meta (t=horizon)
        logger.info("2. Codificando estado meta...")
        clauses.extend(self._encode_goal_state(horizon))
        
        # 3. Frame axioms (persistência de fluentes)
        logger.info("3. Codificando frame axioms...")
        clauses.extend(self._encode_frame_axioms(horizon))
        
        # 4. Precondições das ações
        logger.info("4. Codificando precondições...")
        clauses.extend(self._encode_action_preconditions(horizon))
        
        # 5. Efeitos das ações
        logger.info("5. Codificando efeitos...")
        clauses.extend(self._encode_action_effects(horizon))
        
        # 6. Exclusão mútua de ações (at-most-one)
        logger.info("6. Codificando exclusão mútua de ações...")
        clauses.extend(self._encode_action_mutex(horizon))
        
        logger.info(f"\n✓ Codificação completa:")
        logger.info(f"  Variáveis: {self.next_var - 1}")
        logger.info(f"  Cláusulas: {len(clauses)}")
        
        return clauses, self.int_to_var
    
    def _get_var(self, name: str, time: int) -> int:
        """Obtém ou cria variável SAT para proposição/ação em tempo t"""
        key = f"{name}@{time}"
        if key not in self.var_to_int:
            self.var_to_int[key] = self.next_var
            self.int_to_var[self.next_var] = key
            self.next_var += 1
        return self.var_to_int[key]
    
    def _encode_initial_state(self) -> List[List[int]]:
        """Codifica estado inicial como cláusulas unitárias"""
        clauses = []
        
        # Proposições verdadeiras no estado inicial
        for prop in self.initial_state:
            clauses.append([self._get_var(prop, 0)])
        
        # Proposições falsas no estado inicial (closed world assumption)
        for prop in self.propositions:
            if prop not in self.initial_state:
                clauses.append([-self._get_var(prop, 0)])
        
        return clauses
    
    def _encode_goal_state(self, horizon: int) -> List[List[int]]:
        """Codifica estado meta"""
        clauses = []
        
        for goal in self.goal_state:
            clauses.append([self._get_var(goal, horizon)])
        
        return clauses
    
    def _encode_frame_axioms(self, horizon: int) -> List[List[int]]:
        """
        Codifica frame axioms (explanatory frame axioms)
        Se p é verdadeiro em t e falso em t+1, então alguma ação que deleta p ocorreu
        Se p é falso em t e verdadeiro em t+1, então alguma ação que adiciona p ocorreu
        """
        clauses = []
        
        for t in range(horizon):
            for prop in self.propositions:
                p_t = self._get_var(prop, t)
                p_t1 = self._get_var(prop, t + 1)
                
                # Ações que adicionam p
                add_actions = [a for a in self.actions if prop in a.add_effects]
                # Ações que deletam p
                del_actions = [a for a in self.actions if prop in a.delete_effects]
                
                # Se p verdadeiro em t e falso em t+1, então alguma ação deletou
                if del_actions:
                    clause = [-p_t, p_t1]
                    for action in del_actions:
                        clause.append(self._get_var(action.name, t))
                    clauses.append(clause)
                else:
                    # Se nenhuma ação deleta p, então p persiste
                    clauses.append([-p_t, p_t1])
                
                # Se p falso em t e verdadeiro em t+1, então alguma ação adicionou
                if add_actions:
                    clause = [p_t, -p_t1]
                    for action in add_actions:
                        clause.append(self._get_var(action.name, t))
                    clauses.append(clause)
                else:
                    # Se nenhuma ação adiciona p, então p permanece falso
                    clauses.append([p_t, -p_t1])
        
        return clauses
    
    def _encode_action_preconditions(self, horizon: int) -> List[List[int]]:
        """
        Codifica precondições das ações
        Se ação a ocorre em t, então suas precondições devem ser verdadeiras em t
        """
        clauses = []
        
        for t in range(horizon):
            for action in self.actions:
                a_t = self._get_var(action.name, t)
                
                for precond in action.preconditions:
                    p_t = self._get_var(precond, t)
                    # a_t => p_t  equivalente a  ¬a_t ∨ p_t
                    clauses.append([-a_t, p_t])
        
        return clauses
    
    def _encode_action_effects(self, horizon: int) -> List[List[int]]:
        """
        Codifica efeitos das ações
        Se ação a ocorre em t, então seus efeitos são verdadeiros em t+1
        """
        clauses = []
        
        for t in range(horizon):
            for action in self.actions:
                a_t = self._get_var(action.name, t)
                
                # Efeitos positivos
                for add_eff in action.add_effects:
                    p_t1 = self._get_var(add_eff, t + 1)
                    # a_t => p_t+1
                    clauses.append([-a_t, p_t1])
                
                # Efeitos negativos
                for del_eff in action.delete_effects:
                    p_t1 = self._get_var(del_eff, t + 1)
                    # a_t => ¬p_t+1
                    clauses.append([-a_t, -p_t1])
        
        return clauses
    
    def _encode_action_mutex(self, horizon: int) -> List[List[int]]:
        """
        Codifica exclusão mútua de ações (at-most-one constraint)
        No máximo uma ação pode ocorrer em cada passo de tempo
        """
        clauses = []
        
        for t in range(horizon):
            # Para cada par de ações, no máximo uma pode ocorrer
            for i, a1 in enumerate(self.actions):
                for a2 in self.actions[i+1:]:
                    a1_t = self._get_var(a1.name, t)
                    a2_t = self._get_var(a2.name, t)
                    # ¬a1_t ∨ ¬a2_t
                    clauses.append([-a1_t, -a2_t])
        
        return clauses


class SATSolver:
    """Wrapper para diferentes SAT solvers"""
    
    def __init__(self, solver_type: str = SAT_SOLVER):
        self.solver_type = solver_type
        
    def solve(self, clauses: List[List[int]]) -> Optional[List[int]]:
        """
        Resolve instância SAT
        Retorna: lista de literais satisfazendo a fórmula, ou None se UNSAT
        """
        if self.solver_type == 'pysat':
            return self._solve_pysat(clauses)
        elif self.solver_type == 'pycosat':
            return self._solve_pycosat(clauses)
        elif self.solver_type == 'z3':
            return self._solve_z3(clauses)
        else:
            raise ValueError(f"Solver desconhecido: {self.solver_type}")
    
    def _solve_pysat(self, clauses: List[List[int]]) -> Optional[List[int]]:
        """Resolve usando PySAT (Glucose3)"""
        solver = Glucose3()
        
        for clause in clauses:
            solver.add_clause(clause)
        
        if solver.solve():
            model = solver.get_model()
            solver.delete()
            return model
        else:
            solver.delete()
            return None
    
    def _solve_pycosat(self, clauses: List[List[int]]) -> Optional[List[int]]:
        """Resolve usando pycosat"""
        result = pycosat.solve(clauses)
        
        if result == "UNSAT":
            return None
        return result
    
    def _solve_z3(self, clauses: List[List[int]]) -> Optional[List[int]]:
        """Resolve usando Z3"""
        solver = Solver()
        
        # Criar variáveis booleanas
        max_var = max(abs(lit) for clause in clauses for lit in clause)
        z3_vars = {i: Bool(f"v{i}") for i in range(1, max_var + 1)}
        
        # Adicionar cláusulas
        for clause in clauses:
            z3_clause = Or([z3_vars[abs(lit)] if lit > 0 else Not(z3_vars[abs(lit)]) 
                           for lit in clause])
            solver.add(z3_clause)
        
        if solver.check() == sat:
            model = solver.model()
            result = []
            for i in range(1, max_var + 1):
                if model.evaluate(z3_vars[i]):
                    result.append(i)
                else:
                    result.append(-i)
            return result
        else:
            return None


class SATPlanSolver:
    """
    SATPLAN: Planejamento via SAT Solving
    Busca iterativa por planos de comprimento crescente
    """
    
    def __init__(self, initial_state: Set[str], goal_state: Set[str], actions: List[Action]):
        self.initial_state = initial_state
        self.goal_state = goal_state
        self.actions = actions
        
        # Extrair todas as proposições
        self.propositions = self._extract_propositions()
        
        self.sat_solver = SATSolver()
        
    def _extract_propositions(self) -> Set[str]:
        """Extrai todas as proposições do problema"""
        props = set()
        
        props.update(self.initial_state)
        props.update(self.goal_state)
        
        for action in self.actions:
            props.update(action.preconditions)
            props.update(action.add_effects)
            props.update(action.delete_effects)
        
        return props
    
    def solve(self, max_horizon: int = 20) -> Optional[List[Action]]:
        """
        Busca iterativa por plano
        Tenta horizontes crescentes até encontrar solução
        """
        logger.info("="*70)
        logger.info("SATPLAN SOLVER")
        logger.info("="*70)
        logger.info(f"Estado inicial: {len(self.initial_state)} proposições")
        logger.info(f"Meta: {sorted(self.goal_state)}")
        logger.info(f"Ações: {len(self.actions)}")
        logger.info(f"Proposições: {len(self.propositions)}")
        logger.info(f"SAT Solver: {self.sat_solver.solver_type}")
        logger.info("")
        
        for horizon in range(1, max_horizon + 1):
            logger.info(f"\n{'='*70}")
            logger.info(f"Tentando horizonte {horizon}")
            logger.info(f"{'='*70}")
            
            # Codificar problema em CNF
            encoder = CNFEncoder(self.initial_state, self.goal_state, 
                               self.actions, self.propositions)
            clauses, var_mapping = encoder.encode(horizon)
            
            # Resolver SAT
            logger.info(f"\nInvocando SAT solver...")
            model = self.sat_solver.solve(clauses)
            
            if model is not None:
                logger.info(f"✓ SAT - Solução encontrada!")
                plan = self._extract_plan(model, var_mapping, horizon)
                
                logger.info("\n" + "="*70)
                logger.info("✓✓✓ PLANO ENCONTRADO! ✓✓✓")
                logger.info("="*70)
                
                return plan
            else:
                logger.info(f"✗ UNSAT - Nenhum plano com {horizon} passos")
        
        logger.info("\n" + "="*70)
        logger.info("✗ Nenhum plano encontrado até horizonte máximo")
        logger.info("="*70)
        return None
    
    def _extract_plan(self, model: List[int], var_mapping: Dict[int, str], 
                     horizon: int) -> List[Action]:
        """Extrai plano do modelo SAT"""
        plan = []
        
        # Mapear ações para objetos Action
        action_map = {a.name: a for a in self.actions}
        
        # Para cada passo de tempo
        for t in range(horizon):
            # Encontrar ação executada em t
            for var_int in model:
                if var_int > 0:  # Variável verdadeira
                    var_name = var_mapping.get(var_int, "")
                    
                    if "@" in var_name:
                        name, time_str = var_name.rsplit("@", 1)
                        time = int(time_str)
                        
                        if time == t and name in action_map:
                            plan.append(action_map[name])
                            break
        
        return plan


def main(domain_file: str, problem_file: str):
    """Função principal"""
    logger.info("="*70)
    logger.info("SATPLAN PLANNER - PDDL")
    logger.info("="*70)
    logger.info(f"Domain: {domain_file}")
    logger.info(f"Problem: {problem_file}")
    logger.info(f"Parser: {PARSER_AVAILABLE}")
    logger.info(f"SAT Solver: {SAT_SOLVER}")
    logger.info("="*70)
    logger.info("")
    
    # Parse PDDL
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
    
    # Resolver com SATPLAN
    solver = SATPlanSolver(initial_state, goal_state, actions)
    plan = solver.solve(max_horizon=15)
    
    # Exibir resultado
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
    
    return plan


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Uso: python satplan.py <domain.pddl> <problem.pddl>")
        print("\nExemplo:")
        print("  python satplan.py domain.pddl problem.pddl")
        print("\nBibliotecas necessárias:")
        print("  pip install tarski pddl")
        print("  pip install python-sat  # Recomendado")
        print("  pip install pycosat     # Alternativa")
        print("  pip install z3-solver   # Alternativa")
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