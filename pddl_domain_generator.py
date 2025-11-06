#!/usr/bin/env python3
"""
Planejador STRIPS usando Pyperplan
Resolve problemas PDDL com BFS, A* e outras buscas
Lê arquivos .pddl externos
"""

import sys
import os
import argparse


def solve_pddl(domain_file, problem_file, search_algorithm='bfs', heuristic_name=None):
    """
    Resolve um problema PDDL usando Pyperplan
    
    Args:
        domain_file: caminho para o arquivo de domínio PDDL
        problem_file: caminho para o arquivo de problema PDDL
        search_algorithm: 'bfs', 'astar', 'gbf'
        heuristic_name: 'hff', 'hadd', 'hmax', 'blind', 'landmark', 'lmcut'
    
    Returns:
        plan: lista de ações ou None se não encontrar solução
    """
    
    # Verificar se os arquivos existem
    if not os.path.exists(domain_file):
        print(f"✗ Erro: Arquivo de domínio '{domain_file}' não encontrado!")
        return None
    
    if not os.path.exists(problem_file):
        print(f"✗ Erro: Arquivo de problema '{problem_file}' não encontrado!")
        return None
    
    print(f"Lendo domínio: {domain_file}")
    print(f"Lendo problema: {problem_file}")
    print(f"Algoritmo: {search_algorithm.upper()}")
    if heuristic_name:
        print(f"Heurística: {heuristic_name}")
    print("-" * 60)
    
    try:
        # Importar módulos do pyperplan
        from pyperplan.pddl.parser import Parser
        from pyperplan.grounding import ground
        from pyperplan import search, heuristics
        
        # Parse dos arquivos PDDL
        parser = Parser(domain_file, problem_file)
        domain = parser.parse_domain()
        problem = parser.parse_problem(domain)
        
        print(f"\n✓ Domínio: {domain.name}")
        print(f"✓ Problema: {problem.name}")
        
        # Grounding
        print("\nFazendo grounding das ações...")
        task = ground(problem)
        
        # Verificar atributos disponíveis no task
        if hasattr(task, 'operators'):
            print(f"✓ Ações ground geradas: {len(task.operators)}")
        elif hasattr(task, 'actions'):
            print(f"✓ Ações ground geradas: {len(task.actions)}")
        
        if hasattr(task, 'facts'):
            print(f"✓ Fatos: {len(task.facts)}")
        
        if hasattr(task, 'initial_state'):
            print(f"✓ Estado inicial: {len(task.initial_state)} predicados")
        
        if hasattr(task, 'goals'):
            print(f"✓ Objetivos: {len(task.goals)} predicados")
        
        # Preparar busca
        print(f"\nExecutando busca {search_algorithm.upper()}...")
        
        # Obter função de busca
        if search_algorithm == 'bfs':
            search_func = search.breadth_first_search
        elif search_algorithm == 'astar':
            search_func = search.astar_search
        elif search_algorithm == 'gbf':
            search_func = search.greedy_best_first_search
        else:
            print(f"✗ Algoritmo '{search_algorithm}' não encontrado!")
            return None
        
        # Executar busca
        if search_algorithm == 'bfs':
            # BFS não precisa de heurística
            solution = search_func(task)
        else:
            # A* e GBF precisam de heurística
            if not heuristic_name:
                print(f"✗ Algoritmo '{search_algorithm}' requer uma heurística!")
                return None
            
            # Obter classe de heurística
            if heuristic_name == 'hff':
                from pyperplan.heuristics.relaxation import hFFHeuristic
                heuristic = hFFHeuristic(task)
            elif heuristic_name == 'hadd':
                from pyperplan.heuristics.relaxation import hAddHeuristic
                heuristic = hAddHeuristic(task)
            elif heuristic_name == 'hmax':
                from pyperplan.heuristics.relaxation import hMaxHeuristic
                heuristic = hMaxHeuristic(task)
            elif heuristic_name == 'blind':
                from pyperplan.heuristics.blind import BlindHeuristic
                heuristic = BlindHeuristic(task)
            elif heuristic_name == 'landmark':
                from pyperplan.heuristics.landmarks import LandmarkHeuristic
                heuristic = LandmarkHeuristic(task)
            elif heuristic_name == 'lmcut':
                from pyperplan.heuristics.lm_cut import LmCutHeuristic
                heuristic = LmCutHeuristic(task)
            else:
                print(f"✗ Heurística '{heuristic_name}' não encontrada!")
                return None
            
            solution = search_func(task, heuristic)
        
        if solution:
            print(f"\n{'='*60}")
            print(f"✓ SOLUÇÃO ENCONTRADA!")
            print(f"{'='*60}")
            print(f"Tamanho do plano: {len(solution)} ações\n")
            return solution
        else:
            print("\n✗ Nenhuma solução encontrada.")
            return None
            
    except Exception as e:
        print(f"✗ Erro: {e}")
        import traceback
        traceback.print_exc()
        return None


def print_plan(plan):
    """Imprime o plano de forma formatada"""
    if not plan:
        print("Nenhum plano para exibir.")
        return
    
    print("PLANO:")
    print("-" * 60)
    for i, action in enumerate(plan, 1):
        print(f"{i}. {action}")
    print("-" * 60)


def save_plan(plan, output_file):
    """Salva o plano em um arquivo"""
    if not plan:
        print("Nenhum plano para salvar.")
        return
    
    try:
        with open(output_file, 'w') as f:
            for i, action in enumerate(plan, 1):
                f.write(f"{i}. {action}\n")
        print(f"\n✓ Plano salvo em: {output_file}")
    except Exception as e:
        print(f"✗ Erro ao salvar plano: {e}")


def list_available_options():
    """Lista algoritmos e heurísticas disponíveis"""
    print("\n" + "="*60)
    print("OPÇÕES DISPONÍVEIS")
    print("="*60)
    
    print("\nALGORITMOS DE BUSCA:")
    searches = ['bfs', 'astar', 'gbf']
    for s in searches:
        print(f"  - {s}")
    
    print("\nHEURÍSTICAS:")
    heuristics_list = ['hff', 'hadd', 'hmax', 'blind', 'landmark', 'lmcut']
    for h in heuristics_list:
        print(f"  - {h}")
    print()


def main():
    """Função principal com argumentos de linha de comando"""
    
    parser = argparse.ArgumentParser(
        description='Planejador STRIPS usando Pyperplan',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos de uso:
  # BFS
  python planner.py domain.pddl problem.pddl
  
  # A* com heurística FF
  python planner.py domain.pddl problem.pddl -s astar -H hff
  
  # Greedy Best-First com heurística Add
  python planner.py domain.pddl problem.pddl -s gbf -H hadd
  
  # Salvar plano em arquivo
  python planner.py domain.pddl problem.pddl -o plano.txt
  
  # Listar opções disponíveis
  python planner.py --list
        """
    )
    
    searches = ['bfs', 'astar', 'gbf']
    heuristics_list = ['hff', 'hadd', 'hmax', 'blind', 'landmark', 'lmcut']
    
    parser.add_argument('domain', nargs='?', help='Arquivo de domínio PDDL')
    parser.add_argument('problem', nargs='?', help='Arquivo de problema PDDL')
    parser.add_argument('-s', '--search', 
                        default='bfs',
                        choices=searches,
                        help='Algoritmo de busca (padrão: bfs)')
    parser.add_argument('-H', '--heuristic',
                        choices=heuristics_list,
                        help='Heurística (necessária para astar e gbf)')
    parser.add_argument('-o', '--output',
                        help='Arquivo de saída para salvar o plano')
    parser.add_argument('--list', action='store_true',
                        help='Lista algoritmos e heurísticas disponíveis')
    
    args = parser.parse_args()
    
    # Listar opções
    if args.list:
        list_available_options()
        return
    
    # Verificar argumentos obrigatórios
    if not args.domain or not args.problem:
        parser.print_help()
        print("\n✗ Erro: Você deve fornecer os arquivos de domínio e problema!")
        print("   Exemplo: python planner.py domain.pddl problem.pddl")
        sys.exit(1)
    
    # Verificar se heurística é necessária
    if args.search in ['astar', 'gbf'] and not args.heuristic:
        print(f"✗ Erro: O algoritmo '{args.search}' requer uma heurística!")
        print("   Use -H para especificar (ex: -H hff)")
        print("\nHeurísticas disponíveis:")
        for heur in heuristics_list:
            print(f"  - {heur}")
        sys.exit(1)
    
    print("\n" + "="*60)
    print("PLANEJADOR STRIPS - PYPERPLAN")
    print("="*60 + "\n")
    
    # Resolver problema
    plan = solve_pddl(args.domain, args.problem, 
                      search_algorithm=args.search, 
                      heuristic_name=args.heuristic)
    
    # Exibir plano
    if plan:
        print_plan(plan)
        
        # Salvar em arquivo se especificado
        if args.output:
            save_plan(plan, args.output)
    
    print("\n" + "="*60)
    print("EXECUÇÃO CONCLUÍDA")
    print("="*60 + "\n")


if __name__ == "__main__":
    main()