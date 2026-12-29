"""Citation-search workbook in the same format as PRISMA.xlsx (screening) and PICO.xlsx (extraction and quality).
Usage: python snow_workbook2.py <private.xlsx> <public.xlsx>"""
import os
from config import WORK, PRISMA, PICO, TXT, OCR
import sys, os, re, datetime
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from snow_decisions import TA_CHANGES, FT_EXCLUDED, SAME_STUDY, X, SCOPE, MIN_LINKS, FINAL_INCLUDED, SAME_SEED

OUT_PRIV, OUT_PUB = sys.argv[1], sys.argv[2]
D = pd.read_pickle(os.path.join(WORK, 'candidates_ta.pkl')).copy()
D['nlinks'] = D.seeds.fillna('').apply(lambda s: len({SAME_SEED.get(x, x) for x in s.split(', ') if x}))
D['nreports'] = D.seeds.fillna('').apply(lambda s: len([x for x in s.split(', ') if x]))
sid = lambda i: f'CIT_{i:04d}'
N = 5000  # rows covered by the formulas

CODE = {'CIT_SCOPE_EDGE': 'EXC_CIT_EDGE', 'CIT_SCOPE_OUTCOME': 'EXC_CIT_OUTCOME', 'CIT_SCOPE_VENUE': 'EXC_CIT_VENUE'}
SCOPE_NOTE = {
    'EXC_CIT_EDGE': 'Cumpre os critérios, mas fica fora do âmbito da pesquisa de citações: a decisão é em edge, fog, MEC, contínuo edge-cloud ou redes 5G/6G.',
    'EXC_CIT_OUTCOME': 'Cumpre os critérios, mas fica fora do âmbito da pesquisa de citações: só mede o sucesso ou a validade das ações ou configurações, ou a exatidão de previsões, e não o efeito no custo, no tempo, na latência ou na utilização.',
    'EXC_CIT_VENUE': 'Cumpre os critérios, mas fica fora do âmbito da pesquisa de citações: revista não coberta pelas bases pesquisadas (Scopus, IEEE Xplore, ACM DL, arXiv).',
}
NOFULL = {535: 'Não obtido: sem acesso pela UMinho (SpringerLink, Lecture Notes in Computer Science).'}
FT_INC = {
    8: 'Agentes de linguagem desenham heurísticas para a colocação online de VMs (trace da Huawei Cloud); rácio de desempenho médio de 96,9%, +11,1% face ao SchedRL.',
    23: 'O LLM escolhe as VMs e/ou escalona as tarefas de workflows científicos (simulação com preços da AWS); as combinações com métodos clássicos igualam ou superam estes em makespan, custo e emissões.',
    133: 'O LLM compila políticas em linguagem natural em restrições de SLO e objetivos de custo de um solver e de um agente PPO (DeathStarBench); violações de SLO de 18,3% para 7,2%.',
    216: 'Escolhe o tipo de instância EC2 de jobs de HPC antes de correrem (análise de programas + LLM); −54% de tempo e −44% de custo face a restrições de especialistas com o SkyPilot.',
    290: 'Agente com memória persistente gera políticas para multicast multi-cloud e routing de pedidos entre réplicas de um LLM; melhor do que pesquisa evolutiva, o Glia e a melhor solução humana.',
    291: 'O OpenEvolve gera heurísticas para problemas de sistemas, incluindo jobs com prazo em instâncias spot; até 16% mais poupança numa região e cerca de 35% em várias, por até 30 USD por problema.',
    1479: 'O OpenEvolve gera algoritmos para problemas de sistemas, incluindo jobs com prazo em instâncias spot; até 16% mais poupança do que o estado da arte numa região, por menos de 20 USD por pesquisa; em várias regiões, a vantagem sobre um baseline afinado à mão aparece como 26%, cerca de 30% ou 48% em partes diferentes do relatório.',
    310: 'Pesquisa guiada por LLM gera heurísticas seguras por construção (VMs spot, cache, memória em camadas); até 4,9 vezes mais poupança no escalonamento de VMs spot.',
    325: 'Modelo fundacional de telemetria estima a duração dos jobs para o backfilling EASY (replay de logs); bounded slowdown médio até cerca de 77% menor do que com as estimativas dos utilizadores.',
    441: 'O LLM gera orientações para um agente de RL seguro que coloca pods, escala réplicas e ajusta quotas (Kubernetes simulado); −39% a −68% de violações de SLO.',
    1035: 'Llama2-7B adaptado decide a próxima fase e os executores de jobs Spark (simulador do Decima); tempo de conclusão 6,8% a 41,3% melhor do que os baselines.',
    1142: 'Destila o NetLLM num híbrido Mamba com 5,48% do tamanho e 3,96 vezes o débito; supera os baselines no escalonamento de jobs.',
    1756: 'LLMs de fronteira escrevem a política de escalonamento de uma plataforma serverless de pipelines de dados (simulador Eudoxia); débito +263% a +371% face a FIFO.',
}
BIB = {8: 'wu2026mico', 23: 'carvalho2026llmcs', 133: 'qiu2026policycomp', 216: 'laurenzano2026incisor', 290: 'karimi2026engram',
       291: 'cheng2025letbarbarians', 1479: 'cheng2025barbarians', 310: 'dwivedula2025vulcan', 325: 'zhang2026centile',
       441: 'ren2026llmsaferl', 1035: 'wu2024netllm', 1142: 'xia2025mamba4net', 1756: 'tagliabue2025eudoxia'}

# Data extraction, same columns and vocabulary as PICO.xlsx (Data_Extraction)
DE_COLS = ['Study_ID', 'BibTeX_Key', 'Study_Summary', 'P_Platform', 'P_Workload', 'I_Architecture', 'I_LLM_Model', 'C_Baseline',
           'O_Cost_Saving', 'O_Runtime_Impact', 'O_Queue_Latency', 'Relevance_to_Dissertation', 'Identified_Gap', 'I_LLM_Role',
           'I_Resources_Adjusted', 'O_Evaluation_Type', 'O_LLM_Overhead', 'I_LLM_Adaptation', 'Same_Study_As',
           'Code_LLM_Role', 'Code_LLM_Adaptation', 'Code_Evaluation_Type', 'Code_Queue_Latency']
DE = {
 216: ['Sistema de submissão de jobs de HPC na cloud que escolhe o tipo de instância antes da execução, só com o executável, os inputs e o comando: ferramentas de análise de programas extraem informação e um LLM de código infere as restrições de hardware e escolhe a instância.',
       'AWS EC2 (cloud pública)', 'Jobs de HPC (aplicações compiladas e em Python)', 'Análise de programas + raciocínio de um LLM, antes da execução',
       'LLMs de código de fronteira (Claude); também Qwen3.5-35B e Llama 3.3', 'Restrições derivadas por especialistas + seleção de instâncias do SkyPilot',
       '−44% no custo das instâncias face ao baseline', '−54% no tempo de execução; a instância escolhida funcionou em todas as primeiras execuções',
       'Não reportado', 'Alto; escolhe o tipo de máquina de jobs batch antes de correrem, embora sem histórico nem plataforma de ML gerida',
       'Só o tipo de instância; jobs isolados sem histórico; fora de uma plataforma de ML gerida', 'Decide (escolhe a instância)',
       'Tipo de instância EC2', 'Cloud pública', 'Não reportado', 'Zero-shot, com ferramentas de análise de programas',
       'Decide', 'Zero-shot', 'Cloud pública', 'Não reportada'],
 23: ['Escalonamento multiobjetivo (makespan, custo e emissões) de workflows científicos na cloud em duas fases: escolha de um grupo de VMs (MILP ou LLM) e escalonamento das tarefas (heurísticas como HEFT e PEFT, ou LLM), com raciocínio passo a passo do LLM.',
      'Cloud simulada com preços da AWS e dados de carbono', 'Cinco workflows científicos reais (DAGs)', 'Duas fases; variantes só LLM, MILP + LLM e heurística + LLM',
      'GPT-5, Gemini 2.5 Flash e DeepSeek', 'HEFT, PEFT e MILP', 'As combinações com LLM igualam ou superam os métodos clássicos em custo (valores por cenário no artigo)',
      'Idem para o makespan; o GPT-5 gera escalonamentos válidos com mais frequência', 'Não reportado',
      'Médio; escolha de VMs e escalonamento de pipelines (DAGs) com custo', 'Só simulação; workflows científicos; sem fila nem plataforma de ML',
      'Decide (escolhe VMs ou escalona tarefas)', 'Grupo de VMs e atribuição das tarefas', 'Simulação', 'Não reportado',
      'Zero-shot com chain-of-thought', 'Decide', 'Zero-shot', 'Simulação', 'Não reportada'],
 1035: ['Adapta um LLM a tarefas de redes, entre elas o escalonamento de jobs num cluster: um encoder multimodal, uma cabeça específica da tarefa e adaptação low-rank com RL offline; escolhe a próxima fase de cada job e o número de executores.',
        'Simulador de cluster Spark (do Decima)', 'Jobs Spark com fases (DAGs)', 'LLM adaptado com encoder e cabeça de decisão, sem geração de texto',
        'Llama2-7B', 'Decima e heurísticas', 'Não medido', 'Tempo de conclusão dos jobs 6,8% a 41,3% melhor do que os baselines', 'Não reportado',
        'Médio; escalonamento de jobs batch, mas só em simulação', 'Só simulação; não escolhe o tipo de máquina', 'Decide',
        'Ordem das fases e número de executores', 'Simulação', 'Não reportado', 'Fine-tuning (LoRA com RL offline)',
        'Decide', 'Fine-tuning', 'Simulação', 'Não reportada'],
 1142: ['Destila o conhecimento do NetLLM num modelo híbrido com camadas Mamba, para as mesmas tarefas de redes, incluindo o escalonamento de jobs num cluster.',
        'Simulador de cluster Spark (do Decima)', 'Jobs Spark com fases (DAGs)', 'Modelo destilado com cabeça de decisão',
        'Híbrido Mamba destilado do Llama2-7B (NetLLM)', 'NetLLM e Decima', 'Não medido', 'Supera os baselines no escalonamento de jobs (valores no artigo)',
        'Não reportado', 'Baixo; mostra que um modelo pequeno destilado pode decidir', 'Só simulação; não escolhe o tipo de máquina', 'Decide',
        'Ordem das fases e número de executores', 'Simulação', 'Débito 3,96 vezes o do NetLLM com 5,48% dos parâmetros; latência por decisão não medida',
        'Fine-tuning (destilação)', 'Decide', 'Fine-tuning', 'Simulação', 'Não reportada'],
 325: ['Modelo fundacional generativo pré-treinado na telemetria de um operador e avaliado pelas decisões que suporta, reproduzidas com logs históricos: estimativas da duração de jobs para o backfilling EASY e provisionamento de ligações de rede.',
       'Clusters de HPC e rede do operador (logs históricos)', 'Jobs de HPC e ligações de rede', 'Modelo de telemetria pré-treinado; os quantis alimentam o escalonador',
       'Modelo próprio (CENTILE)', 'Estimativas dos utilizadores, regra em uso e previsores por tarefa', 'Não medido',
       'Bounded slowdown médio até cerca de 77% menor; violações da regra de provisionamento reduzidas para cerca de metade',
       'Incluída no bounded slowdown (espera + execução)', 'Médio; prever a duração dos jobs a partir do histórico',
       'Replay sem aplicar as decisões; não escolhe recursos diretamente', 'Prevê ou estima',
       'Estimativas de duração para o backfilling; provisionamento de ligações', 'Simulação', 'Não reportado', 'Pré-treino próprio na telemetria',
       'Prevê ou estima', 'Fine-tuning', 'Simulação', 'Incluída noutra métrica'],
 8: ['Hierarquia de agentes de linguagem que desenha heurísticas para o escalonamento online de VMs (bin packing multidimensional dinâmico), avaliada num trace de cerca de 125 000 pedidos da Huawei Cloud.',
     'Cloud (trace da Huawei Cloud), simulação', 'Pedidos de VMs', 'LLM gera heurísticas (código) offline', 'GPT-4, GPT-3.5, DeepSeek e o3',
     'Best-Fit, First-Fit, Hindsight e SchedRL', 'Não medido em custo', 'Rácio de desempenho médio de 96,9%; +11,1% face ao SchedRL',
     'Não aplicável', 'Baixo; colocação de VMs', 'Só simulação; coloca VMs, não dimensiona jobs', 'Gera política (heurística)',
     'Colocação de VMs nos hosts', 'Simulação', 'Não reportado', 'Zero-shot (geração de heurísticas offline)',
     'Gera configuração ou política', 'Zero-shot', 'Simulação', 'Não aplicável'],
 310: ['Restringe o LLM a interfaces pequenas que isolam a lógica de decisão e usa pesquisa guiada por LLM para gerar heurísticas especializadas e seguras por construção para VMs spot, cache e memória em camadas.',
       'VMs spot, caches e memória em camadas', 'Jobs com prazo em VMs spot e outros problemas', 'Pesquisa guiada por LLM gera funções de decisão sem estado',
       'Claude Opus e Sonnet (Claude Code)', 'Heurísticas desenhadas por humanos', 'Até 4,9 vezes mais poupança no escalonamento de VMs spot',
       'Até 2 vezes menor miss ratio na cache e até 14% mais desempenho na memória em camadas', 'Não reportado',
       'Médio; gerar políticas de recursos com garantias de segurança', 'VMs spot em simulação; não dimensiona jobs de ML', 'Gera política (heurística)',
       'Escalonamento de VMs spot, eviction, tiering', 'Simulação e testbed', 'Não reportado', 'Zero-shot (pesquisa offline)',
       'Gera configuração ou política', 'Zero-shot', 'Simulação e testbed', 'Não reportada'],
 291: ['Usa ferramentas de pesquisa evolutiva com LLMs (OpenEvolve e outras) para descobrir algoritmos em vários problemas de sistemas, verificados em simuladores; inclui jobs com prazo em instâncias spot e colocação de experts em GPUs.',
       'Simuladores de problemas de sistemas (VMs spot, serving de mixture-of-experts, outros)', 'Jobs com prazo, serving de LLMs e outros',
       'Pesquisa evolutiva offline com LLMs', 'GPT-5, Gemini 3 e outros (via OpenEvolve)', 'Melhores algoritmos conhecidos',
       'Até 16% mais poupança (7% em média) numa região; cerca de 35% face a um baseline de especialista em várias regiões',
       'Rebalanceamento de experts 13 vezes mais rápido', 'Não reportado', 'Médio; gerar políticas para instâncias spot',
       'Só simulação; vários problemas, poucos de recursos', 'Gera política (algoritmos)', 'Instâncias spot ou on-demand; colocação de experts',
       'Simulação', 'Até 30 USD e algumas horas por problema (pesquisa offline); sem custo em runtime', 'Zero-shot (pesquisa evolutiva offline)',
       'Gera configuração ou política', 'Zero-shot', 'Simulação', 'Não reportada'],
 290: ['Agente com memória persistente (Engram) que otimiza políticas de sistemas em várias sessões; aplicado a multicast multi-cloud e ao routing de pedidos entre réplicas de um LLM.',
       'Simuladores: transferências multi-cloud e serving de LLMs', 'Transferências de dados e pedidos de inferência', 'Agente com memória gera políticas (código) offline',
       'o3', 'Pesquisa evolutiva (EoH, FunSearch, OpenEvolve), Glia e especialista', 'Custo de 622 USD contra 626 USD da melhor solução humana no multicast',
       'Melhor tempo de resposta médio no routing de pedidos', 'Incluída no tempo de resposta do routing (como no Glia)',
       'Baixo; geração de políticas com memória entre sessões', 'Só simulação; não dimensiona jobs', 'Gera política (código)',
       'Planos de transferência; routing de pedidos', 'Simulação', 'Não reportado', 'Zero-shot (agente offline)',
       'Gera configuração ou política', 'Zero-shot', 'Simulação', 'Incluída noutra métrica'],
 133: ['Compila políticas operacionais escritas em linguagem natural numa representação estruturada (restrições de SLO, objetivos de custo, regras de recurso) que um solver com restrições e um agente PPO aplicam ao escalonar microserviços sob picos de carga.',
       'Microserviços (DeathStarBench)', 'Rede social com picos de carga sintéticos', 'LLM como compilador de políticas; solver + PPO decidem',
       'Não identificado', 'Autoscaling por regras, DRL sozinho e LLM a decidir diretamente', 'Não medido em dinheiro',
       'Violações de SLO de 18,3% para 7,2%; latência P99 −37,2% face às regras e −21,0% face ao DRL', 'Não reportado',
       'Médio; traduzir políticas dos utilizadores em restrições para um otimizador', 'Só simulação; microserviços', 'Traduz intenções (políticas)',
       'Restrições de SLO e objetivos de custo do escalonador', 'Simulação', 'Não reportado', 'Zero-shot',
       'Traduz intenções', 'Zero-shot', 'Simulação', 'Não reportada'],
 441: ['O LLM gera orientações para um agente de RL seguro que coloca pods, escala réplicas e ajusta as quotas de CPU e memória de uma aplicação de microserviços, com um digital twin para testar as ações.',
       'Kubernetes simulado (Online Boutique)', 'Microserviços', 'LLM gera orientações; RL seguro decide; digital twin valida',
       'Não identificado', 'Cinco baselines, incluindo HPA, regras e PPO', 'Custo normalizado −14% a −34%', 'Violações de SLO −39% a −68%',
       'Não reportado', 'Médio; LLM a orientar um otimizador com garantias', 'Só simulação; microserviços', 'Apoia um otimizador (RL)',
       'Colocação de pods, réplicas, quotas de CPU e memória', 'Simulação', 'Não reportado', 'Zero-shot',
       'Apoia um otimizador', 'Zero-shot', 'Simulação', 'Não reportada'],
 1756: ['LLMs de fronteira escrevem a política de escalonamento de uma plataforma serverless de pipelines de dados (Bauplan), verificada no seu simulador (Eudoxia) com feedback estruturado, em ciclos de geração e verificação.',
        'Plataforma serverless de pipelines de dados (Bauplan), simulador Eudoxia', 'Pipelines de dados', 'Geração e verificação de políticas em ciclo',
        'GPT-5, Claude Sonnet 4.5 e Opus 4.1; GPT-5-mini', 'Política FIFO', 'Não medido', 'Débito +263% a +371% face a FIFO; o GPT-5-mini não melhorou',
        'Não reportado', 'Alto; escalonamento de pipelines de dados com políticas geradas por LLM', 'Só simulação; preliminar',
        'Gera política (código)', 'Política de escalonamento (recursos por função)', 'Simulação', '1,65 a 37,27 USD e 36 a 138 min por pesquisa; sem custo em runtime',
        'Zero-shot (geração e verificação offline)', 'Gera configuração ou política', 'Zero-shot', 'Simulação', 'Não reportada'],
}
DE[1479] = ['Usa uma ferramenta de pesquisa evolutiva com LLMs (OpenEvolve) para descobrir algoritmos em quatro problemas de sistemas, verificados em simuladores, entre eles jobs com prazo em instâncias spot e o rebalanceamento de experts de modelos mixture-of-experts em GPUs.',
       'Simuladores de problemas de sistemas (VMs spot, serving de mixture-of-experts, outros)', 'Jobs com prazo, serving de LLMs e outros',
       'Pesquisa evolutiva offline com LLMs', 'Conjuntos de modelos como o3, GPT-5 e Gemini 2.5 Pro, e também GPT-4o (via OpenEvolve)', 'Melhores algoritmos conhecidos e baselines afinados à mão',
       'Até 16% mais poupança (7% em média) do que o estado da arte numa região; em várias regiões, 26%, cerca de 30% ou 48% face a um baseline afinado à mão, conforme a parte do relatório (inconsistente)',
       'Rebalanceamento de experts 5 vezes mais rápido', 'Não reportado', 'Médio; gerar políticas para instâncias spot',
       'Só simulação; vários problemas, poucos de recursos', 'Gera política (algoritmos)', 'Instâncias spot ou on-demand; colocação de experts',
       'Simulação', 'Menos de 20 USD e cerca de 5 horas por pesquisa (offline); sem custo em runtime', 'Zero-shot (pesquisa evolutiva offline)',
       'Gera configuração ou política', 'Zero-shot', 'Simulação', 'Não reportada']
for _k, _v in DE.items(): assert len(_v) == 20, (_k, len(_v))
QA = {216: [1, 0, 1, 0.5, 0, 0], 23: [1, 1, 0, 1, 0, 0], 1035: [1, 0, 0, 0.5, 0.5, 1], 1142: [1, 0, 0, 0.5, 0.5, 1],
      325: [1, 1, 0, 0.5, 0, 1], 8: [1, 1, 0, 0.5, 0, 1], 310: [1, 0.5, 1, 0.5, 0, 0], 291: [1, 1, 0, 0.5, 1, 0.5],
      1479: [1, 0, 0, 0.5, 1, 0.5], 290: [1, 1, 0, 0.5, 0, 0], 133: [1, 0.5, 0, 1, 0, 0], 441: [1, 1, 0, 0.5, 0, 0],
      1756: [1, 0.5, 0, 0.5, 1, 1]}
ORDER = FINAL_INCLUDED

# numbering of the one-by-one screening, to resolve the internal duplicate
T = D[D.scr].sort_values(['year', 'title'], na_position='first').reset_index()
n2idx = dict(zip(range(1, len(T) + 1), T['index']))

def ta_note(i, r):
    note = str(r.note) if isinstance(r.note, str) else ''
    note = note.replace('(regra)', '(regra automática)').replace('(proposta por palavras-chave, revista pelo título)', '(por palavras-chave, revisto pelo título)')
    note = note.replace(' (alterado após verificar os metadados)', ' (após verificar os metadados)')
    note = re.sub(r'^(Incluído|Excluído)\s*(\([^)]*\))?[:.]?\s*', '', note)
    return 'TA: ' + note.strip() if note.strip() else None

rows = []
for i, r in D.iterrows():
    dup = r.status != 'New'
    ta = ft = code = '-' if not dup else '-'
    code = None
    if i in TA_CHANGES:
        r = r.copy(); r.ta = TA_CHANGES[i][0]; r.code = 'EXC_LANG' if TA_CHANGES[i][1] == 'NOT_EN' else TA_CHANGES[i][1]
        r.note = TA_CHANGES[i][2] + ' (após verificar os metadados)'
    notes = None; same = None; dupof = None
    if not dup and r.nlinks < MIN_LINKS:
        rows.append(dict(Study_ID=sid(i), Source=r.direction, Title=r.title, Year=None if pd.isna(r.year) else int(r.year), Dup='No', TA='-', FT='-',
                         Code='EXC_CIT_LINK', Dupof=None, DOI=r.doi if isinstance(r.doi, str) and r.doi else None,
                         Authors=r.authors if isinstance(r.authors, str) else None, Venue=r.venue if isinstance(r.venue, str) and r.venue else None,
                         Abstract=r.abstract if isinstance(r.abstract, str) and r.abstract else (r.ref_string if isinstance(r.ref_string, str) else None),
                         Notes=('Ligado a dois relatórios do mesmo estudo incluído (SCO_148 e SCO_340), ou seja, a um só estudo (regra automática); não triado.' if r.nreports >= 2 else 'Ligado a um só estudo incluído (regra automática); não triado.'), Same=None, Seeds=r.seeds, Via=r.via))
        continue
    if dup:
        ta = ft = '-'
        d = str(r.dup_of) if isinstance(r.dup_of, str) else ''
        m = re.search(r'n\.º\s*(\d+)', d)
        dupof = sid(n2idx[int(m.group(1))]) if m else d or None
    else:
        ta = r.ta
        notes = ta_note(i, r)
        if ta == 'Excluded':
            ft = '-'; code = r.code
        else:
            if i in NOFULL:
                ft, code, ftn = 'Excluded', 'EXC_NOFULL', NOFULL[i]
            elif i in FT_EXCLUDED:
                ft, code, ftn = 'Excluded', FT_EXCLUDED[i][0], FT_EXCLUDED[i][1]
            elif i in SCOPE:
                ft, code = 'Excluded', CODE[SCOPE[i]]
                x = X.get(i); ftn = SCOPE_NOTE[code] + (f' Estudo: {x[0]}; papel {x[3]}.' if x and x[3] else '')
            elif i in FINAL_INCLUDED:
                ft, code, ftn = 'Included', '-', 'Incluído. ' + FT_INC[i]
            else:
                raise ValueError(i)
            notes = (notes + ' | ' if notes else '') + 'FT: ' + ftn
            if i in SAME_STUDY: same = sid(SAME_STUDY[i])
    year = None if pd.isna(r.year) else int(r.year)
    rows.append(dict(Study_ID=sid(i), Source=r.direction, Title=r.title, Year=year, Dup='Yes' if dup else 'No', TA=ta, FT=ft, Code=code,
                     Dupof=dupof, DOI=r.doi if isinstance(r.doi, str) and r.doi else None, Authors=r.authors if isinstance(r.authors, str) else None,
                     Venue=r.venue if isinstance(r.venue, str) and r.venue else None,
                     Abstract=r.abstract if isinstance(r.abstract, str) and r.abstract else (r.ref_string if isinstance(r.ref_string, str) else None),
                     Notes=notes, Same=same, Seeds=r.seeds, Via=r.via))

F = Font(name='Calibri', size=11); FB = Font(name='Calibri', size=11, bold=True)
CTR = Alignment(horizontal='center', vertical='center', wrap_text=True)

def header(ws, cols, center=False, widths=None):
    ws.append(cols)
    for c in ws[1]:
        c.font = FB
        if center: c.alignment = CTR
    if widths:
        for k, w in widths.items(): ws.column_dimensions[k].width = w

def build(path, public):
    wb = Workbook()
    # ---- Progress (as in PRISMA.xlsx) ----
    p = wb.active; p.title = 'Progress'
    S = 'Screening!'
    prog = [['Full-text reading progress'], ['Updates automatically from the Screening sheet.'], [], ['Indicator', 'n', '%'],
            ['Reports sought for retrieval', f'=COUNTIF({S}F2:F{N},"Included")'],
            ['Reports not retrieved', f'=COUNTIF({S}H2:H{N},"EXC_NOFULL")'],
            ['Reports to read', '=B5-B6'],
            ['Read', '=B9+B10', '=IF(B7=0,0,B8/B7)', '=REPT("█",ROUND(20*C8,0))&REPT("░",20-ROUND(20*C8,0))'],
            ['    Included after reading', f'=COUNTIF({S}G2:G{N},"Included")', None, 'Must match the reports recorded in Data_Extraction.'],
            ['    Excluded after reading', f'=COUNTIFS({S}G2:G{N},"Excluded",{S}H2:H{N},"<>EXC_NOFULL")'],
            ['Still to read', f'=COUNTIFS({S}F2:F{N},"Included",{S}G2:G{N},"")', '=IF(B7=0,0,B11/B7)'],
            ['Check (read + still to read = reports to read)', '=IF(B8+B11=B7,"OK","Check column G of Screening")']]
    for row in prog: p.append(row)
    for row in p.iter_rows():
        for c in row: c.font = F
    p['A1'].font = FB; [setattr(p.cell(4, k), 'font', FB) for k in (1, 2, 3)]
    p['C8'].number_format = '0%'; p['C11'].number_format = '0%'
    for k, w in {'A': 46, 'B': 9, 'C': 8, 'D': 62}.items(): p.column_dimensions[k].width = w

    # ---- Search (as in PRISMA.xlsx) ----
    s = wb.create_sheet('Search')
    header(s, ['Search_ID', 'Database', 'Execution_Date', 'Search_String (Query)', 'Applied_Filters', 'Raw_Hits (n)', 'Export_File'], True,
           {'A': 10, 'B': 30, 'C': 15, 'D': 70, 'E': 14, 'F': 12.3, 'G': 30})
    L = pd.read_pickle(os.path.join(WORK, 'links_oa.pkl'))
    nb, nf = int((L.direction == 'Backward').sum()), int((L.direction == 'Forward').sum())
    npdf = len(pd.read_pickle(os.path.join(WORK, 'pdfrefs.pkl'))); ns2 = len(pd.read_pickle(os.path.join(WORK, 's2_forward.pkl')))
    dt = datetime.datetime(2026, 12, 9)
    for row in [['CIT_1', 'OpenAlex', dt, 'Backward: works referenced by each of the 62 included reports', None, nb, 'snow_fetch.py'],
                ['CIT_2', 'Reference lists of the full texts', dt, 'Backward: references parsed from the PDFs of the 62 included reports', None, npdf, 'snow_pdfrefs.py'],
                ['CIT_3', 'OpenAlex', dt, 'Forward: works that cite each of the 62 included reports', None, nf, 'snow_fetch.py'],
                ['CIT_4', 'Semantic Scholar', dt, 'Forward: works that cite each of the 62 included reports', None, ns2, 'snow_s2.py']]:
        s.append(row)
    for row in s.iter_rows(min_row=2):
        for c in row: c.font = F; c.alignment = Alignment(vertical='center')
        row[2].number_format = 'yyyy-mm-dd'
    s.append([]); s.append(['Raw hits overlap across sources and seeds; after merging, 2134 unique records were listed in Screening.'])

    # ---- Screening (as in PRISMA.xlsx, plus Seed_Study_ID and Found_In) ----
    sc = wb.create_sheet('Screening')
    cols = ['Study_ID', 'Source', 'Title', 'Year', 'Duplicate?', 'Screen: Title/Abs', 'Screen: Full-Text', 'Exclusion_Reason', 'Final_Eligibility',
            'Duplicate_of', 'DOI', 'Authors', 'Venue', 'Abstract (not distributed)' if public else 'Abstract', 'Notes', 'Same_Study_As', 'Seed_Study_ID', 'Found_In']
    header(sc, cols, False, {'A': 11, 'B': 21.6, 'C': 120, 'D': 9.9, 'E': 10, 'F': 16.1, 'G': 15.7, 'H': 16.9, 'I': 14.3, 'J': 12.3, 'K': 30,
                             'L': 30, 'M': 30, 'N': 30, 'O': 60, 'P': 16, 'Q': 18, 'R': 22})
    for k, r in enumerate(rows, start=2):
        sc.append([r['Study_ID'], r['Source'], r['Title'], r['Year'], r['Dup'], r['TA'], r['FT'], r['Code'],
                   f'=IF(F{k}="Excluded","Excluded",IF(G{k}="Included","Included",IF(AND(F{k}="Included",G{k}=""),"Pending","Excluded")))',
                   r['Dupof'], r['DOI'], r['Authors'], r['Venue'], None if public else r['Abstract'], r['Notes'], r['Same'], r['Seeds'], r['Via']])
    for row in sc.iter_rows(min_row=2):
        for c in row: c.font = F
    codes = '"EXC_ENV,EXC_TECH,EXC_WORKLOAD,EXC_METRICS,EXC_SCOPE,EXC_TYPE,EXC_NOFULL,EXC_LANG,EXC_CIT_EDGE,EXC_CIT_OUTCOME,EXC_CIT_VENUE,EXC_CIT_LINK"'
    for rng, f1 in [(f'E2:E{N}', '"Yes,No"'), (f'F2:G{N}', '"Included,Excluded"'), (f'H2:H{N}', codes)]:
        dv = DataValidation(type='list', formula1=f1, allow_blank=True); sc.add_data_validation(dv); dv.add(rng)

    # ---- Flowchart (as in PRISMA.xlsx) ----
    fc = wb.create_sheet('Flowchart')
    header(fc, ['PRISMA Flow Diagram Step', 'Thesis Flowchart Box Label', 'Excel Formula', None, 'Exclusion Code', 'Description',
                'Full-Text Count Formula', 'Title/Abstract Count Formula'], True, {'A': 26, 'B': 52, 'C': 18.7, 'E': 18, 'F': 86.3, 'G': 24.7, 'H': 24.7})
    left = [('Total Identification', 'Records identified from citation searching, unique (n)', f'=COUNTA({S}A2:A{N})'),
            ('Pre-screening', 'Records removed before screening: already found by the database search, included or duplicated (n)', f'=COUNTIF({S}E2:E{N}, "Yes")'),
            ('Pre-screening (automatic rule)', 'Records removed before screening: linked to only one included study (n)', f'=COUNTIF({S}H2:H{N}, "EXC_CIT_LINK")'),
            ('Screening Input', 'Records screened by title and abstract (n)', f'=COUNTIF({S}F2:F{N}, "Included")+COUNTIF({S}F2:F{N}, "Excluded")'),
            ('Title/Abstract Screening', 'Records excluded after title/abstract screening (n)', f'=COUNTIF({S}F2:F{N}, "Excluded")'),
            ('Retrieval Assessment', 'Reports sought for retrieval (n)', f'=COUNTIF({S}F2:F{N}, "Included")'),
            ('Retrieval Failure', 'Reports not retrieved (n)', f'=COUNTIF({S}H2:H{N}, "EXC_NOFULL")'),
            ('Full-Text Eligibility', 'Reports assessed for eligibility, full text (n)', '=C7-C8'),
            ('Full-Text Exclusions', 'Reports excluded after full-text assessment (n)', f'=COUNTIFS({S}G2:G{N}, "Excluded", {S}H2:H{N}, "<>EXC_NOFULL")'),
            ('Final Inclusion: reports', 'Reports of included studies (n)', f'=COUNTIF({S}I2:I{N}, "INCLUDED")'),
            ('Final Inclusion: studies', 'Studies included in the review (n), counting reports of the same study once (Screening, column P)',
             f'=C11-SUMPRODUCT(({S}I2:I{N}="Included")*({S}P2:P{N}<>""))'),
            ('Full-Text Pending', 'Reports still awaiting full-text assessment (n), for tracking only, not a PRISMA box', f'=COUNTIF({S}I2:I{N}, "Pending")')]
    right = [('EXC_ENV', 'Non-cloud / non-cluster environment'), ('EXC_TECH', 'No LLM or foundation-model decision component'),
             ('EXC_WORKLOAD', 'Optional: no component comparable to ML or data-processing jobs'),
             ('EXC_METRICS', 'No measured outcome of the proposed approach (cost, performance, utilisation or decision quality)'),
             ('EXC_SCOPE', 'LLM used, but not for resource allocation or configuration'),
             ('EXC_TYPE', 'Not a primary study, or not an article or preprint (e.g. a thesis)'),
             ('EXC_LANG', 'Not written in English'),
             ('EXC_CIT_EDGE', 'Outside the scope of citation searching: edge, fog, MEC, edge-cloud continuum or 5G/6G networks'),
             ('EXC_CIT_OUTCOME', 'Outside the scope of citation searching: no effect on cost, runtime, latency, utilisation or SLO violations measured'),
             ('EXC_CIT_VENUE', 'Outside the scope of citation searching: venue not covered by the four databases searched'),
             ('EXC_NOFULL', "Full text not retrieved (reported as 'Reports not retrieved', not as an exclusion)"),
             ('EXC_CIT_LINK', 'Removed before screening by the automatic rule: linked to only one included study')]
    for k in range(max(len(left), len(right) + 1)):
        a = list(left[k]) if k < len(left) else [None, None, None]
        if k < len(right):
            code, desc = right[k]
            b = [code, desc, f'=COUNTIFS({S}G2:G{N}, "Excluded", {S}H2:H{N}, "{code}")', f'=COUNTIFS({S}F2:F{N}, "Excluded", {S}H2:H{N}, "{code}")']
        elif k == len(right):
            b = ['Total Excluded', 'Sum of exclusions after screening (without EXC_NOFULL and EXC_CIT_LINK)', f'=SUM(G2:G{len(right) - 1})', f'=SUM(H2:H{len(right) - 1})']
        else:
            b = [None, None, None, None]
        fc.append(a + [None] + b)
    for row in fc.iter_rows(min_row=2):
        for c in row: c.font = F

    # ---- Criteria (as in PRISMA.xlsx, with the codes of the citation search) ----
    cr = wb.create_sheet('Criteria')
    header(cr, ['Exclusion Code', 'PICO Element', 'Applied At', 'Exclusion Criterion'], False, {'A': 18, 'B': 24, 'C': 30, 'D': 100})
    src = __import__('openpyxl').load_workbook(PRISMA)['Criteria']
    base = [[src.cell(r, c).value for c in range(1, 5)] for r in range(2, src.max_row + 1)]
    codes_rows = [b for b in base if b[0] and str(b[0]).startswith('EXC_')]
    general = [b for b in base if b[0] and not str(b[0]).startswith('EXC_')]
    for b in codes_rows:
        if b[0] == 'EXC_TYPE':
            b = [b[0], b[1], b[2], 'Not a primary study: survey or review, position or vision paper, book, chapter, editorial, standard or proceedings index; or not published as an article or preprint (e.g. a thesis).']
        cr.append(b)
    cr.append(['EXC_LANG', 'Language', 'Title/abstract', 'The report is not written in English.'])
    cr.append(['EXC_CIT_EDGE', 'Population (environment)', 'Full text (citation searching only)', 'The report meets the criteria, but the decision concerns edge, fog, MEC, the edge–cloud continuum or mobile networks (5G/6G), not cloud data centres or clusters.'])
    cr.append(['EXC_CIT_OUTCOME', 'Outcomes', 'Full text (citation searching only)', 'The report meets the criteria, but it measures only the success or validity of the actions or configurations generated, or the accuracy of predictions, not an effect on cost, runtime, latency, utilisation or SLO violations against a baseline.'])
    cr.append(['EXC_CIT_VENUE', 'Publication types', 'Full text (citation searching only)', 'The report meets the criteria, but it was published in a venue not covered by the four databases searched (Scopus, IEEE Xplore, ACM Digital Library, arXiv).'])
    cr.append(['EXC_CIT_LINK', 'Citation searching', 'Before screening (citation searching only)', 'Automatic rule: the record is linked to only one included study (it cites or is cited by only one of the 62 included reports), so it was not screened.'])
    cr.append([None] * 4)
    for b in general:
        if b[0] == 'Multiple reports':
            b = [b[0], 'Reports of the same study are kept as separate reports and counted once as a study (column P of Screening, Same_Study_As). No included study of the citation search has more than one report.', None, None]
        if b[0] == 'Rule-based pre-screening':
            b = [b[0], 'Only records linked to at least two included studies were screened (EXC_CIT_LINK for the others). Among them, records whose title and abstract contain no term related to language or foundation models, or no term related to resources, and records published before 2019 were flagged by keyword rules (snow_ta.py) and their titles were checked; they are marked "regra automática" in the Notes.', None, None]
        if b[0] == 'Publication types':
            b = [b[0], 'Journal articles, conference papers and preprints. When a preprint and its published version were both retrieved, the published version was kept.', None, None]
        if b[0] == 'Language':
            b = [b[0], 'English. One record written in Portuguese was excluded (EXC_LANG).', None, None]
        cr.append(b)
    cr.append(['Scope of citation searching', 'Decided on 9 December 2026 and applied only to the records of the citation search: only records linked to at least two included studies were screened (EXC_CIT_LINK), and of the reports that met the criteria, only those on cloud data centres or clusters, that measure an effect on cost, runtime, latency, utilisation or SLO violations, and that were published in venues covered by the four databases were included (EXC_CIT_EDGE, EXC_CIT_OUTCOME, EXC_CIT_VENUE).', None, None])
    cr.append(['Seeds', 'The 62 reports of the 61 studies included from the database search (PRISMA.xlsx), recorded in column Q of Screening (Seed_Study_ID).', None, None])
    for row in cr.iter_rows(min_row=2):
        for c in row: c.font = F
    for r in range(2, cr.max_row + 1):
        if cr.cell(r, 1).value == 'General Eligibility':
            cr.cell(r, 1).font = FB; cr.cell(r, 2).font = FB

    # ---- Data_Extraction (as in PICO.xlsx) ----
    de = wb.create_sheet('Data_Extraction')
    header(de, DE_COLS, True, {'A': 10, 'B': 22, 'C': 49.3, 'D': 19.9, 'E': 20, 'F': 28, 'G': 30, 'H': 36, 'I': 22, 'J': 22, 'K': 19.7,
                                'L': 20.3, 'M': 16.9, 'N': 14.6, 'O': 16, 'P': 10.6, 'Q': 32, 'R': 30, 'S': 16, 'T': 24, 'U': 24, 'V': 24, 'W': 24})
    for i in ORDER:
        v = DE[i]
        de.append([sid(i), BIB[i]] + v[:16] + [sid(SAME_STUDY[i]) if i in SAME_STUDY else None] + v[16:])
    for row in de.iter_rows(min_row=2):
        for c in row: c.font = F
    for rng, f1 in [('T2:T500', '"Decide,Apoia um otimizador,Gera configuração ou política,Traduz intenções,Prevê ou estima"'),
                    ('U2:U500', '"Zero-shot,Few-shot,Fine-tuning,RAG,Não descrita"'),
                    ('V2:V500', '"Simulação,Testbed emulado,Testbed físico,Simulação e testbed,Cloud pública,Benchmark offline,Dados de produção,Casos ilustrativos"'),
                    ('W2:W500', '"Medida,Incluída noutra métrica,Não reportada,Não aplicável"')]:
        dv = DataValidation(type='list', formula1=f1, allow_blank=True); de.add_data_validation(dv); dv.add(rng)
    de.freeze_panes = 'C2'

    # ---- Extraction_Progress (as the Progress sheet of PICO.xlsx) ----
    ep = wb.create_sheet('Extraction_Progress')
    filled = '*'.join(f'(Data_Extraction!{chr(65+k)}2:{chr(65+k)}500<>"")' for k in range(18))
    for row in [['Data extraction progress'], ['Updates automatically from the Data_Extraction sheet.'], [], ['Indicator', 'n'],
                ['Reports recorded', '=COUNTA(Data_Extraction!A2:A500)'], ['    With every field filled', f'=SUMPRODUCT({filled})'],
                ['    With empty fields', '=B5-B6'], ['Studies (same study counted once)', '=B5-COUNTA(Data_Extraction!S2:S500)'], [],
                ["Reports recorded must equal 'Included after reading' (Progress); studies must equal 'Studies included in the review' (Flowchart)."]]:
        ep.append(row)
    for row in ep.iter_rows():
        for c in row: c.font = F
    ep['A1'].font = FB; ep['A4'].font = FB; ep['B4'].font = FB
    ep.column_dimensions['A'].width = 46; ep.column_dimensions['B'].width = 9

    if public:  # the quality assessment was not validated and is not used in the dissertation
        wb.save(path)
        return
    # ---- Quality_Assessment and QA_Criteria (as in PICO.xlsx) ----
    qa = wb.create_sheet('Quality_Assessment')
    header(qa, ['Study_ID', 'Same_Study_As', 'QA1_NonLLM_Baseline', 'QA2_Repeated_Runs', 'QA3_Real_System', 'QA4_LLM_Contribution',
                'QA5_LLM_Overhead', 'QA6_Artifacts', 'QA_Total'], True, {'A': 12, 'B': 15, 'C': 14, 'D': 14, 'E': 14, 'F': 14, 'G': 14, 'H': 14, 'I': 14})
    for k, i in enumerate(ORDER, start=2):
        qa.append([sid(i), sid(SAME_STUDY[i]) if i in SAME_STUDY else None] + QA[i] + [f'=SUM(C{k}:H{k})'])
    last = len(ORDER) + 1
    qa.append([])
    qa.append(['Mean per study (second reports excluded)', None] +
              [f'=SUMPRODUCT({c}2:{c}{last}*($B$2:$B${last}=""))/SUMPRODUCT(--($B$2:$B${last}=""))' for c in 'CDEFGHI'])
    for row in qa.iter_rows(min_row=2):
        for c in row: c.font = F
    for r in range(2, last + 1): qa.cell(r, 9).number_format = '0.0'
    for c in 'CDEFGHI': qa[f'{c}{last + 2}'].number_format = '0.00'
    dv = DataValidation(type='decimal', operator='between', formula1='0', formula2='1', allow_blank=True); qa.add_data_validation(dv); dv.add(f'C2:H{last}')
    qa.freeze_panes = 'B2'
    qc = wb.create_sheet('QA_Criteria')
    srcq = __import__('openpyxl').load_workbook(PICO)['QA_Criteria']
    for r in range(1, srcq.max_row + 1):
        v = [srcq.cell(r, c).value for c in range(1, 5)]
        if v[0] == 'Status':
            v = ['Status', 'Scored on 9 December 2026 from the extraction and the full texts, with the same criteria as PICO.xlsx.', None, None]
        qc.append(v)
    for row in qc.iter_rows():
        for c in row: c.font = F
    for c in qc[1]: c.font = FB
    for k, w in {'A': 24, 'B': 48, 'C': 48, 'D': 48}.items(): qc.column_dimensions[k].width = w
    wb.save(path)

build(OUT_PRIV, public=False)
build(OUT_PUB, public=True)
print('ok', len(rows))
