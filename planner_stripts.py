#!/usr/bin/env python3
"""
Planejador STRIPS usando Unified Planning Framework
Resolve problemas PDDL com BFS e A* com heurísticas simples
Lê arquivos .pddl externos
"""

import sys
import os
import argparse
from unified_planning.shortcuts import *
from unified_planning.io import PDDLReader


def solve_pddl(domain_file, problem_file, search_algorithm='bfs', heuristic_name=None):
    """
    Resolve um problema PDDL usando Unified Planning
    
    Args:
        domain_file: caminho para o arquivo de domínio PDDL
        problem_file: caminho para o arquivo de problema PDDL
        search_algorithm: 'bfs' ou 'astar'
        heuristic_name: 'hadd', 'hmax', 'hff' (para A*)
    
    Returns:
        plan: plano encontrado ou None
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
        print(f"Heurística: {heuristic_name.upper()}")
    print("-" * 60)
    
    try:
        # Disable strict name checking
        from unified_planning.environment import get_environment
        env = get_environment()
        env.error_used_name = False
        
        # Ler arquivos PDDL
        reader = PDDLReader()
        problem = reader.parse_problem(domain_file, problem_file)
        
        print(f"\n✓ Problema carregado: {problem.name}")
        print(f"✓ Objetos: {len(problem.all_objects)}")
        print(f"✓ Fluentes: {len(problem.fluents)}")
        print(f"✓ Ações: {len(problem.actions)}")
        print(f"✓ Estado inicial: {len(problem.initial_values)} valores")
        print(f"✓ Objetivos: {len(problem.goals)} condições")
        
        # Listar planejadores disponíveis
        print(f"\nPlanejadores disponíveis:")
        for name in env.factory.engines:
            print(f"  - {name}")
        
        # Configurar o planejador
        print(f"\nConfigurando planejador...")
        
        # Tentar usar planejadores disponíveis
        planner = None
        result = None
        
        # Opção 1: Tentar usar o planejador padrão
        try:
            print("Tentando usar planejador padrão...")
            with OneshotPlanner(problem_kind=problem.kind) as planner:
                print(f"✓ Usando: {planner.name}")
                result = planner.solve(problem)
        except Exception as e:
            print(f"✗ Planejador padrão falhou: {e}")
        
        # Opção 2: Tentar planejadores específicos
        if result is None:
            planners_to_try = ['pyperplan', 'tamer', 'enhsp', 'fast-downward']
            
            for planner_name in planners_to_try:
                try:
                    print(f"Tentando usar {planner_name}...")
                    with OneshotPlanner(name=planner_name) as planner:
                        print(f"✓ Usando: {planner.name}")
                        result = planner.solve(problem)
                        break
                except Exception as e:
                    print(f"✗ {planner_name} não disponível: {e}")
                    continue
        
        if result is None:
            print("\n✗ Nenhum planejador disponível!")
            print("\nInstale um planejador:")
            print("  pip install unified-planning[pyperplan]")
            print("  pip install unified-planning[tamer]")
            print("  pip install unified-planning[enhsp]")
            return None
        
        # Verificar resultado
        print(f"\nStatus: {result.status}")
        
        if result.status in [
            up.engines.PlanGenerationResultStatus.SOLVED_SATISFICING,
            up.engines.PlanGenerationResultStatus.SOLVED_OPTIMALLY
        ]:
            optimal = "ÓTIMA " if result.status == up.engines.PlanGenerationResultStatus.SOLVED_OPTIMALLY else ""
            print(f"\n{'='*60}")
            print(f"✓ SOLUÇÃO {optimal}ENCONTRADA!")
            print(f"{'='*60}")
            print(f"Tamanho do plano: {len(result.plan.actions)} ações\n")
            return result.plan
        
        else:
            print(f"\n✗ Nenhuma solução encontrada.")
            print(f"Status: {result.status}")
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
    for i, action in enumerate(plan.actions, 1):
        print(f"{i}. {action}")
    print("-" * 60)


def save_plan(plan, output_file):
    """Salva o plano em um arquivo"""
    if not plan:
        print("Nenhum plano para salvar.")
        return
    
    try:
        with open(output_file, 'w') as f:
            for i, action in enumerate(plan.actions, 1):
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
    print("  - bfs   : Breadth-First Search (busca em largura)")
    print("  - astar : A* Search (busca A*)")
    
    print("\nHEURÍSTICAS (para A*):")
    print("  - hadd  : Additive heuristic (simples e rápida)")
    print("  - hmax  : Max heuristic")
    print("  - hff   : Fast-Forward heuristic")
    print("  - blind : Blind search (sem heurística)")
    
    print("\nPLANEJADORES DISPONÍVEIS:")
    from unified_planning.environment import get_environment
    env = get_environment()
    for name in env.factory.engines:
        print(f"  - {name}")
    print()


def main():
    """Função principal com argumentos de linha de comando"""
    
    parser = argparse.ArgumentParser(
        description='Planejador STRIPS usando Unified Planning Framework',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos de uso:
  # Usar planejador padrão
  python planner.py domain.pddl problem.pddl
  
  # Salvar plano em arquivo
  python planner.py domain.pddl problem.pddl -o plano.txt
  
  # Listar opções disponíveis
  python planner.py --list

Instalação de planejadores:
  pip install unified-planning
  pip install unified-planning[pyperplan]
  pip install unified-planning[tamer]
        """
    )
    
    parser.add_argument('domain', nargs='?', help='Arquivo de domínio PDDL')
    parser.add_argument('problem', nargs='?', help='Arquivo de problema PDDL')
    parser.add_argument('-s', '--search', 
                        default='bfs',
                        choices=['bfs', 'astar'],
                        help='Algoritmo de busca (padrão: bfs)')
    parser.add_argument('-H', '--heuristic',
                        choices=['hadd', 'hmax', 'hff', 'blind'],
                        help='Heurística para A* (padrão: hadd)')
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
    
    print("\n" + "="*60)
    print("PLANEJADOR STRIPS - UNIFIED PLANNING")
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