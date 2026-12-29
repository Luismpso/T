import os
from config import WORK, PRISMA, PICO, TXT, OCR
# Full-text decisions and first-pass data extraction for the citation search (proposals, to be confirmed by the author).
# Keys are the row indices of candidates_ta.pkl (Snow ID = CIT_%04d).

# Records whose title/abstract decision changes after a closer look at the metadata
TA_CHANGES = {
    61:   ("Excluded", "NOT_EN",   "Registo em português (título e texto); só foram considerados estudos em inglês."),
    397:  ("Excluded", "EXC_TYPE", "Dissertação (UPCommons, DOI de dissertação); só foram considerados artigos de revista, de conferência e preprints."),
    1851: ("Excluded", "EXC_TYPE", "Tese de mestrado (Oslo Metropolitan University), pela referência; só foram considerados artigos de revista, de conferência e preprints."),
}

# Full-text exclusions
FT_EXCLUDED = {
    136: ("EXC_SCOPE", "O LLM propõe ações de remediação de falhas em microserviços (reinícios, rollbacks, etc.) e o GuardedAct estima o raio de impacto num digital twin antes de as executar; o foco é a segurança da reparação de incidentes, não a alocação ou configuração de recursos. Caso de fronteira."),
    221: ("EXC_METRICS", "Compara as recomendações de vários LLMs sobre o algoritmo de balanceamento de carga a usar em 512 cenários, mas só descreve que algoritmos são escolhidos; não mede o desempenho, o custo nem a qualidade dessas escolhas. Caso de fronteira."),
    302: ("EXC_SCOPE", "Avalia LLMs como assistentes de desenho de sistemas em rede (service mesh, balanceamento, tipo de autoscaling, colocação); o LLM aconselha a arquitetura, não aloca nem configura recursos. Caso de fronteira."),
    351: ("EXC_SCOPE", "RAG com janela de contexto dinâmica para gerar código e configurações de pipelines de ML cloud-native; o que se avalia é a qualidade do código gerado, não decisões de recursos."),
    396: ("EXC_METRICS", "Cloudent: agente que gera e aplica IaC; a avaliação é descrita de forma genérica e não há resultados quantitativos atribuíveis à abordagem. Caso de fronteira."),
    401: ("EXC_TYPE", "Tese de diploma (NTUA, junho de 2026), não um artigo; só foram considerados artigos de revista, de conferência e preprints."),
    403: ("EXC_TECH", "PAAG é uma barreira estatística de persistência para as ações de um enquadramento de intent-based networking; o artigo não usa nenhum LLM nem modelo pré-treinado."),
    412: ("EXC_SCOPE", "Agentes LLM coordenam a reconfiguração de funções de rede 5G por GitOps; a avaliação mede o sucesso da reconfiguração, não decisões sobre recursos de computação. Caso de fronteira."),
    984: ("EXC_METRICS", "Enquadramento de intent-based networking para 6G com IA generativa (GPT-3.5); só tem uma prova de conceito indicativa, sem resultados medidos."),
    1775: ("EXC_SCOPE", "SafeRemed: camada de segurança para agentes de remediação de falhas (fiabilidade da telemetria); o foco é a reparação de incidentes, não a alocação de recursos."),
    1837: ("EXC_SCOPE", "VeriOps-Agent: o LLM propõe causas e planos de reparação de incidentes, filtrados por evidência; mede a taxa de correções erradas, não decisões sobre recursos."),
    2037: ("EXC_SCOPE", "DiCE-C: o LLM gera o código distribuído da aplicação; a poupança vem da execução em GPUs mais pequenas, decidida pelo sistema e não pelo LLM. Caso de fronteira."),
    425: ("EXC_TECH", "Os agentes que colocam os serviços usam um grafo de conhecimento (CIMKG) para interpretar as intenções; o artigo só refere LLMs no trabalho relacionado. A confirmar."),
    1984: ("EXC_TYPE", "Projeto de mestrado (Stockholm University, 2024), não um artigo; trata do troubleshooting do Kubernetes."),
}

# Reports of the same study (second report -> first)
SAME_STUDY = {1479: 291, 384: 377}

# First-pass extraction of the included studies
# fields: short, platform, workload, role, model, adaptation, resources, evaluation, baselines, note
X = {
 8:   ("MiCo", "Cloud data centre (VM traces)", "VM requests (online multidimensional bin packing)", "G", "GPT-4, GPT-3.5, DeepSeek, o3", "ZS/FS in a heuristic-design loop", "VM placement on hosts", "Sim", "Best-Fit, First-Fit, Hindsight, SchedRL", ""),
 30:  ("LAIM scheduling (IoE)", "Edge servers at base stations", "Heterogeneous IoE tasks", "D", "GPT-4o, Gemma 2", "ZS (a confirmar)", "Computing resources of edge nodes", "Sim", "RL-based scheduling (a confirmar)", "Artigo de revista (IEEE Network) com caso de estudo."),
 31:  ("Agentic DRL for visual GenAI", "Edge-cloud network", "Generic and specialised visual GenAI inference", "O", "LLM not identified (a confirmar)", "ZS (a confirmar)", "Inference scheme and edge/cloud resources", "Sim", "Four baselines, e.g. stochastic inference (SIA)", ""),
 56:  ("RAGAM-AI", "MEC units", "Edge services", "O", "LLM not identified (a confirmar)", "ZS", "Compute resources of MEC units", "Sim", "RL policies without LLM feedback", "O LLM dá o feedback da recompensa a um SAC multiagente."),
 71:  ("Privacy-aware intent orchestration", "Kubernetes + ONOS (cloud-edge testbed)", "Edge-to-cloud applications with privacy intents", "T", "GPT-4o, DeepSeek-V3, Claude 3", "ZS/FS", "Pod placement (node affinity) and traffic steering", "Tb", "Manual configuration", ""),
 82:  ("STEPS", "Edge servers", "Edge AI services requested in natural language", "T", "Qwen3.5-4B, Qwen3.5-2B", "FT (a confirmar)", "Admission and assignment of edge resources", "Sim", "(a confirmar)", "O LLM converte pedidos ambíguos em contratos semânticos usados pelo escalonador."),
 92:  ("Continual intent compiler", "Cloud-edge continuum (simulated)", "Application DAGs across layers", "T", "Gemma-2", "FT (continual instruction tuning)", "Parameters of a deterministic controller (placement, scaling)", "Sim", "Prompted LLMs and other translation methods", ""),
 106: ("LLM-AOCO", "Cloud cluster (Azure traces)", "Non-stationary cloud workloads", "O", "GPT-4 / Llama 2 (a confirmar)", "ZS", "Scheduling and resource allocation", "Sim", "Online gradient descent and four other OCO algorithms", ""),
 119: ("BALI", "Cluster scheduler (traces)", "Jobs scheduled by an LLM-guided ILP", "O", "GPT-4 (a confirmar)", "ZS", "When to refresh the LLM guidance of the scheduler", "Sim", "LLMSched fixed-threshold gating, budgeted policies", ""),
 155: ("ICL for DT edge computing", "Edge server serving vehicles", "Vehicular computing tasks", "D", "Llama 3.1 8B (a confirmar)", "ICL (few-shot)", "Task offloading and server resource allocation", "Sim", "MARL/DRL", ""),
 166: ("Multi-turn reasoning offloading", "MEC servers", "Computation-intensive mobile tasks", "D", "Qwen-7B", "FT (SFT + RL)", "Offloading decisions to edge servers", "Sim", "SFT, DRL, heuristics", ""),
 216: ("Incisor", "Public cloud (HPC jobs)", "HPC jobs (executable, inputs, commands)", "D", "Qwen3.5-35B, Llama 3.3, Claude", "ZS with program analysis", "Cloud instance type", "Cl", "Expert constraints + SkyPilot selection", "-54% de tempo e -44% de custo face ao baseline."),
 290: ("Engram", "Multi-cloud and serving clusters (simulators)", "System problems (multi-cloud multicast, LLM request routing, ...)", "G", "o3, o4-mini", "Agentic search with memory", "Transfer plans across clouds; request routing among replicas", "Sim", "Evolutionary search (e.g. OpenEvolve, Glia), human SOTA", ""),
 291: ("ADRS", "Simulators of systems problems", "Spot-instance scheduling, MoE expert placement, transaction scheduling, ...", "G", "GPT-5/o3, Gemini 3", "Evolutionary search (OpenEvolve)", "Use of spot/on-demand instances; expert placement on GPUs", "Sim", "Best-known human-designed algorithms", "Dois relatórios do mesmo estudo (CIT_0291 e CIT_1479)."),
 1479:("ADRS (2nd report)", "", "", "", "", "", "", "", "", "Mesmo estudo que CIT_0291."),
 310: ("Vulcan", "Cloud spot VMs, caches, tiered memory", "Resource-management heuristics", "G", "Claude Opus/Sonnet (Claude Code)", "LLM-driven search", "Spot-VM scheduling; cache eviction; memory tiering", "Sim", "Human-designed heuristics", ""),
 325: ("CENTILE", "HPC cluster and network", "Operational telemetry", "P", "Own telemetry foundation model", "Pre-trained; zero-shot transfer", "Runtime estimates for scheduling; link provisioning", "Sim (replay)", "Last-value and per-task predictors", ""),
 330: ("PreRun", "GPU clusters (benchmark)", "Language-model training and inference jobs", "P", "Qwen3.5-9B, Claude; BERT/T5 encoders", "FT and ZS/FS", "Pre-execution runtime estimates", "Bm", "Regression baselines, analytical estimates", "Estimar a duração conta como estimar as necessidades de recursos (caso de fronteira)."),
 364: ("Jev decision models", "Edge service orchestration testbed", "Natural-language service requests", "T", "Jev, Qwen3.5-4B, DeepSeek-V4, GLM-5", "ZS", "Admission and scheduling of requests on edge nodes", "Tb", "Hosted LLMs and self-hosted decision models", ""),
 370: ("GIPA", "Edge servers", "Service function chains with user mobility", "D", "DeepSeek-R1 (a confirmar)", "ZS", "SFC placement and edge computing resources", "Sim", "Reactive agentic orchestration", ""),
 373: ("IGAA", "Edge servers", "Edge services with dynamic demand", "D", "DeepSeek-R1 / Claude 4 (a confirmar)", "Meta-learning from past experience", "Service placement on edge servers", "Sim", "Scenario-specific methods", ""),
 446: ("AgentVNE", "Cloud-edge infrastructure", "Multi-agent services (agent workflows)", "O", "Qwen3-30B", "ZS", "Placement of agents (virtual network embedding)", "Sim", "Traditional VNE algorithms", ""),
 453: ("Self-calibrating agentic allocation", "Edge nodes (Raspberry Pi 5, Jetson Thor, GPU workstation)", "Containerised AI workloads (black box)", "P", "LLM agents (a confirmar)", "ZS + ARIMA self-calibration", "CPU, GPU and memory needs of workloads", "Tb", "LLM agents without calibration; pure profiling", ""),
 558: ("ACV multi-agent", "Kubernetes (Sock Shop)", "Microservices", "D", "GPT-4", "ZS", "Replicas, autoscaling, resource limits (among other tasks)", "Tb", "None (task success by autonomy level)", "As tarefas misturam gestão de recursos com resolução de falhas (caso de fronteira)."),
 562: ("ServiceOdyssey", "Kubernetes (Sock Shop)", "Microservices", "D", "GPT-4o", "ZS + self-learned knowledge", "Autoscaling, replicas, CPU usage (among other tasks)", "Tb", "Agents without learned knowledge", "Contributo principal: aquisição de conhecimento; avaliado nas tarefas do CIT_0558 (caso de fronteira)."),
 568: ("KubeIntellect", "Kubernetes clusters", "Cluster management requests in natural language", "T", "GPT-4o (a confirmar)", "ZS with tool synthesis", "Kubernetes resources (scaling, configuration)", "Tb", "None (success rate and latency)", "Caso de fronteira: gestão geral do cluster."),
 877: ("IaC error taxonomy", "AWS (Terraform)", "Infrastructure-as-code tasks", "G", "GPT-4o", "ZS + configuration knowledge injection (RAG)", "Cloud resources defined in IaC", "Bm", "LLM without knowledge injection", ""),
 1035:("NetLLM", "Spark cluster simulator (CJS) and network tasks", "Job DAGs (cluster job scheduling)", "D", "Llama 2-7B", "FT (LoRA + RL)", "Executor allocation to job stages", "Sim", "Decima and other learning-based methods", ""),
 1142:("Mamba4Net", "Spark cluster simulator (CJS) and network tasks", "Job DAGs (cluster job scheduling)", "D", "Hybrid Mamba distilled from Llama 2-7B", "Distillation + FT", "Executor allocation to job stages", "Sim", "NetLLM, Decima", ""),
 1687:("IaCGen", "AWS (CloudFormation)", "Infrastructure-as-code tasks", "G", "Claude 3.x, o3, GPT-4o, DeepSeek-V3/R1", "Iterative feedback", "Cloud resources in templates", "Bm", "One-shot generation", ""),
 1699:("Cloud agents (preliminary)", "Azure", "Cloud infrastructure management tasks", "T", "GPT-4o, o3, Gemini", "ZS (agents with SDK/CLI/IaC/portal)", "Provisioning and configuration of cloud resources", "Cl", "Comparison across interfaces", "Estudo preliminar (caso de fronteira)."),
 1756:("Eudoxia policy search", "FaaS runtime (Bauplan) simulator", "Serverless data pipelines", "G", "GPT-5, DeepSeek-R1", "Generate-and-verify loop", "Scheduling policy (resources per function)", "Sim", "Baseline policies", ""),
 1821:("GateLLM", "Serverless platform (traces)", "Serverless functions", "D", "LLM not identified", "ZS (gated)", "Function placement", "Sim", "Full-reasoning baseline, heuristics", ""),
 105: ("LLM constraint programs", "Kubernetes", "Microservices", "G", "LLM not identified", "ZS", "Replicas, CPU and memory within verified bounds", "Tb (a confirmar)", "Production-grade autoscalers (HPA, RL)", ""),
 110: ("URSA", "Cluster (Spark TPC-H DAGs)", "Spark DAG jobs", "O", "GPT-4 / Llama 2 (a confirmar)", "ZS (temperature-diverse samples)", "Task placement on nodes", "Sim", "Deterministic LLM-guided solver, heuristics, RL", ""),
 111: ("CRAI", "48-node cluster (discrete-event simulator)", "Cloud jobs (normal, high-load, bursty)", "O", "GPT-4 (a confirmar)", "ZS", "Choice of scheduling policy profile", "Sim", "Always-invoke, periodic and change-triggered invocation", ""),
 433: ("System One orchestration", "Device-edge-cloud (6G)", "AI service requests", "D", "System One; GPT-4o, GPT-4.1 as baselines", "ZS with typed outputs", "Service and execution-node selection", "Sim (DES + live API calls)", "Four LLMs with structured output", ""),
}

X.update({
 23:  ("LLMCS", "Cloud (simulated VMs)", "Scientific workflows (DAGs), carbon-aware", "O", "GPT-5, DeepSeek, Gemini 2.5 Flash", "ZS with chain-of-thought portfolio selection", "Machine selection and task scheduling (through heuristics and MILP)", "Sim", "Specialist heuristics, MILP (a confirmar)", ""),
 77:  ("Intent-to-Learning", "Computing continuum (multi-domain)", "Services with business intents", "T", "LLM multi-agent system (modelo a confirmar)", "ZS", "Goals and RL environment of an agent that manages network and computing resources", "Tb (a confirmar)", "None (intent met in more than 80% of cases)", "O LLM gera ambientes de RL a partir de intenções (caso de fronteira)."),
 115: ("HiKnow-LAS", "Cloud-edge GPU clusters", "Deep learning inference tasks", "O", "DeepSeek (a confirmar)", "Knowledge-driven prompting", "GPU scheduling at several timescales", "Sim (traces)", "Best-performing baseline schedulers (a confirmar)", "Preprint (SSRN)."),
 133: ("PolicyComp", "Microservices (DeathStarBench)", "Bursty backend workloads", "T", "LLM not identified (a confirmar)", "ZS", "SLO constraints and cost objectives for a solver and a PPO scheduler", "Sim (traces)", "Four competing baselines", ""),
 197: ("PRECOG-Edge", "Edge nodes (decentralised)", "Latency-sensitive distributed tasks", "O", "Qwen2.5", "ZS (constrained reasoning)", "Task scheduling across edge nodes", "Tb", "Reactive scheduling (a confirmar)", ""),
 252: ("LLM-guided MADRL (6G metaverse)", "Cloud-edge (6G)", "Microservice DAGs of XR applications", "O", "Qwen2", "ZS (a confirmar)", "Placement of microservices", "Sim (traces)", "Baseline schedulers", ""),
 278: ("SLMs for Kubernetes intents", "Kubernetes", "Natural-language management requests", "T", "Six SLMs of 220M-7B (e.g. Qwen3-0.6B, Mistral-7B); Claude 4 as reference", "FT (LoRA, QLoRA, Sparse LoRA, IA3)", "Kubernetes resources through generated kubectl commands", "Tb", "Commercial LLM", "Caso de fronteira: gestão geral do cluster."),
 377: ("AgentEdge", "Edge-cloud (6G), emulated", "Services orchestrated from intents", "D", "Qwen3-235B, DeepSeek-V3, Mistral-7B and others", "ZS, multi-agent", "Service placement and resources on edge-cloud nodes", "ETb", "ReAct, LATS", "Dois relatórios do mesmo estudo (CIT_0377 e CIT_0384), com os mesmos resultados."),
 384: ("AgentEdge (2nd report)", "", "", "", "", "", "", "", "", "Mesmo estudo que CIT_0377 (mesmos resultados)."),
 436: ("Agentic 5G core orchestration", "Kubernetes (cloud-native 5G core)", "5G core network functions per slice", "T", "Qwen2.5-14B, Qwen2.5-7B, Llama 3.2 3B, Gemma 3, DeepSeek-R1", "ZS", "Deployment and resource budgets of network functions", "Tb", "Manual configuration and other pipelines", "Caso de fronteira (EXC_ENV), como o SCO_316."),
 441: ("LLM-guided safe RL", "Kubernetes (with a digital twin)", "Distributed cloud workloads", "O", "GPT-4 (a confirmar)", "ZS", "Scheduling by safe RL guided by the LLM", "Sim + Tb", "Five baselines (RL and heuristics)", ""),
 561: ("LLM task matching in ECPN", "Edge computing power network", "Tasks of transport systems", "O", "LLM not identified", "-", "Task matching to edge nodes (MADRL guided by an LLM)", "Sim", "(a confirmar)", "Artigo de revista (IEEE Network)."),
 665: ("Intent-driven NSD generation", "Edge computing cluster (EURECOM 5G facility)", "Network services from natural-language intents", "G", "Mistral 7B, Llama 13B and 34B", "FS + human feedback", "Network service descriptors (including vCPU and memory)", "Tb", "(a confirmar)", "Caso de fronteira."),
 876: ("Semantic IaC provisioning", "Multi-cloud (IaC)", "Infrastructure-as-code for migration between providers", "G", "DeepSeek, Claude 3, GPT-4.1, Gemini 2.0 Flash", "RAG / semantic enrichment", "Cloud resources in IaC", "Bm", "Plain LLM generation", ""),
 1020:("AppleSeed", "Multi-domain infrastructure (cloud and network)", "Infrastructure management intents", "T", "GPT-4, LLaMA", "FS", "Provisioning plans across domains", "Cl", "Sequential execution; translation accuracy", ""),
 1375:("Intent-based Kubernetes configuration", "Kubernetes", "Deployment workloads", "G", "GPT-4, Mistral-7B", "ZS/FS", "Kubernetes deployment configurations", "Tb", "Zero-shot vs few-shot", "Avaliação só da validade das configurações (fraca, mas medida)."),
 1369:("ECO-LLM", "Edge and cloud tiers", "Video analytics applications", "G", "LLM not identified", "ZS (code generated from instructions)", "Placement of application tasks across edge and cloud", "Tb", "Manual implementation", "O LLM gera, a partir de instruções, o código que decide quando mudar tarefas entre edge e cloud."),
 1825:("Agentic data placement", "Cloud-edge continuum storage", "Data-intensive applications", "D", "Qwen3-32B, Gemini 2.5 Flash, Llama 3.3-70B", "ZS", "Data placement across storage nodes", "Sim", "None (accuracy 87-88%)", "Caso de fronteira: recursos de armazenamento."),
})

# Where to get the reports not yet retrieved (suggested source)
TO_GET = {
 23: "ScienceDirect (UMinho)", 77: "IEEE Xplore (UMinho)", 115: "SSRN", 133: "IEEE Xplore (UMinho)",
 197: "ScienceDirect (acesso aberto)", 252: "SpringerLink (acesso aberto)", 278: "IEEE Xplore (acesso aberto, IEEE Access)",
 377: "IEEE Xplore (acesso aberto, TMLCN)", 384: "IEEE Xplore (UMinho)", 403: "IEEE Xplore (UMinho)", 412: "IEEE Xplore (UMinho)",
 425: "ACM Digital Library (acesso aberto)", 436: "IEEE Xplore (UMinho) ou site da CNSM", 441: "IEEE Xplore (UMinho) ou Preprints.org",
 535: "SpringerLink (UMinho)", 561: "IEEE Xplore (UMinho)", 665: "HAL (acesso aberto): hal.science/hal-05045280",
 876: "SBC OpenLib (acesso aberto)", 984: "Zenodo (acesso aberto): zenodo.org/records/11210729", 1020: "IEEE Xplore (UMinho)",
 1369: "ACM Digital Library (UMinho)", 1375: "IEEE Xplore (UMinho)", 1775: "IEEE Xplore (UMinho)", 1825: "IEEE Xplore (UMinho)",
 1837: "IEEE Xplore (UMinho)", 1984: "Não localizado: procurar 'Girdhar, Leveraging LLM in Kubernetes, 2024' (citado pelo SCO_391)",
 2037: "Não localizado: Rao, Coviello, Mellone e Lal, 'LLM-based distributed code generation and cost-efficient execution in the cloud', CLOUD 2025, pp. 114-121 (citado pelo SCO_495)",
}

# Scope of the citation search (decided on 9 December 2026, applied only to the records of the citation search):
# P core = cloud data centres and clusters; O core = an effect on cost, runtime, latency, utilisation or SLO violations
# measured against a baseline; venue covered by the databases searched (Scopus, IEEE Xplore, ACM DL, arXiv).
SCOPE_NOTES = {
 'CIT_SCOPE_EDGE':    'Cumpre os critérios de elegibilidade, mas fica fora do âmbito da pesquisa de citações: a decisão é em edge, fog, MEC, contínuo edge-cloud ou redes 5G/6G.',
 'CIT_SCOPE_OUTCOME': 'Cumpre os critérios de elegibilidade, mas fica fora do âmbito da pesquisa de citações: só mede o sucesso ou a validade das ações ou configurações, ou a exatidão de previsões, não o efeito no custo, no tempo, na latência ou na utilização.',
 'CIT_SCOPE_VENUE':   'Cumpre os critérios de elegibilidade, mas fica fora do âmbito da pesquisa de citações: revista não coberta pelas bases pesquisadas (Scopus, IEEE Xplore, ACM DL, arXiv). A verificar na lista de fontes do Scopus.',
}
SCOPE = {}
for i in [30,31,56,71,77,82,92,115,155,166,197,252,364,370,373,377,384,433,446,453,561,665,1369,1825,436]: SCOPE[i]='CIT_SCOPE_EDGE'
for i in [278,330,558,562,568,877,1687,1699,876,1375,1020]: SCOPE[i]='CIT_SCOPE_OUTCOME'
for i in [105,106,110,111,119,1821]: SCOPE[i]='CIT_SCOPE_VENUE'
# role of LLMCS revised after reading the abstract: the LLM selects the machines or schedules the tasks
X[23] = ("LLMCS", "Cloud (AWS prices, simulated)", "Scientific workflows (DAGs): makespan, cost and carbon", "D", "GPT-5, DeepSeek, Gemini 2.5 Flash", "ZS with chain-of-thought portfolio selection", "VM selection and task scheduling", "Sim", "HEFT, PEFT and MILP hybrids", "Variantes: só LLM, MILP + LLM e heurísticas + LLM.")

# Automatic rule, adopted on 9 December 2026 after a first pass over all the records, to keep the number of studies
# manageable: only records linked to at least two included studies (citing them or cited by them) are screened; the others
# are removed before screening (EXC_CIT_LINK) by snow_workbook.py, whatever decision is recorded for them above.
MIN_LINKS = 2
FINAL_INCLUDED = [23, 1035, 8, 310, 1479, 133]
SAME_STUDY.pop(1479, None)
# Links are counted by study: SCO_148 and SCO_340 are two reports of the same study (DIRAL-DT), so a record linked to both
# of them, and to no other included report, is linked to a single included study.
SAME_SEED = {'SCO_340': 'SCO_148'}
