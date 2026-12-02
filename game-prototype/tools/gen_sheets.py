r"""Generate the animation sheets with Nano Banana 2 (see tools/nano.py for key and budget).

    ..\.venv\Scripts\python tools\gen_sheets.py hero_run            # one attempt
    ..\.venv\Scripts\python tools\gen_sheets.py hero_run --tries 2
    ..\.venv\Scripts\python tools\gen_sheets.py --list

Attempts land in art-gen/ (ignored by git). The chosen one is copied to art-src/<name>.png,
which tools/cut_all.py cuts into public/frames/. Each call is stateless, so every prompt
carries the full rules and says what each attached reference is.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from nano import GEN, generate  # noqa: E402

SPRITES = HERE.parents[1] / "assets" / "sprites"   # original sheets (read only)

RULES = """Você vai criar uma FOLHA DE ANIMAÇÃO quadro a quadro para um jogo de celular, fiel ao personagem das imagens de referência anexas.

PERSONAGEM: idêntico à referência: mesmas proporções, cores, roupas, acessórios e traço. Não redesenhe nem "melhore" o personagem.

ESTILO: cartoon retrô anos 90 como na referência: contorno preto grosso e uniforme, cores chapadas com uma sombra (cel shading), brilho simples, luz vindo de cima à esquerda. Sem textura, sem degradê complexo, sem brilho/halo/glow em volta do personagem.

FORMATO: imagem horizontal com fundo BRANCO liso e uniforme (#FFFFFF), sem sombra no chão, sem degradê, sem xadrez. Grade invisível de {cols} colunas x {rows} linhas, células iguais, um quadro por célula, centralizado, sem encostar nas bordas da célula nem nos vizinhos. Ordem de leitura: da esquerda para a direita, linha de cima e depois a de baixo. Não desenhe linhas de grade, moldura, números nem texto.

REGRAS DE ANIMAÇÃO:
- O personagem tem EXATAMENTE o mesmo tamanho em todos os quadros: mesma altura, mesma largura do corpo, mesma espessura de contorno.
- Ele fica no mesmo lugar, como numa esteira: os pés que estão no chão ficam na mesma altura da célula em todos os quadros (exceto quando o quadro pede pulo ou voo).
- Só mudam braços, pernas, inclinação e o sobe-e-desce do corpo. Rosto, roupa e acessórios continuam iguais.
- Os ciclos fecham em loop: o último quadro emenda no primeiro.
- Nada além do personagem: sem chão, sombra, poeira, linhas de movimento, suor, estrelinhas ou balões.
- "Vista de lado" = perfil de 3/4 virado para a DIREITA. "Perna próxima" = a mais perto da câmera; "perna distante" = a do outro lado.
"""

STYLE = "Estilo: cartoon retrô anos 90 igual às referências anexas (contorno preto grosso e uniforme, cores chapadas com uma sombra, brilho simples, luz de cima à esquerda). Sem texto, sem letras, sem números, sem personagens."

JOBS: dict[str, dict] = {
    "hero_run": dict(
        refs=["ref_quiabo.png", "hero_walk.png"],
        about="Imagem 1: ficha de referência do Quiabo Mocassim. Imagem 2: a folha dele ANDANDO, que está correta: use exatamente esse desenho, essas proporções e esse sombreamento do lado distante.",
        ask="""Folha: Quiabo Mocassim CORRENDO, vista de lado, ciclo de 8 quadros. Use o personagem EXATAMENTE como na folha "andando" (imagem 2), só que correndo. Como na folha andando, a perna e o braço do lado distante ficam um pouco mais escuros (sombreados), para dar para ver qual é qual. Corpo levemente inclinado para a frente, braços dobrados em ângulo reto, sempre o braço oposto à perna da frente.
1. Contato: perna próxima (clara) esticada à frente, calcanhar tocando o chão; perna distante (escura) atrás; braço distante (escuro) à frente, braço próximo (claro) atrás.
2. Amortecimento: perna próxima dobrada embaixo do corpo recebendo o peso, corpo no ponto mais baixo; perna distante passando por trás.
3. Passagem: perna próxima reta apoiada; joelho da perna distante subindo à frente.
4. Voo: os dois pés fora do chão; perna próxima esticada para trás, joelho da perna distante alto à frente; corpo no ponto mais alto.
5. Contato trocado: perna distante (escura) esticada à frente, perna próxima (clara) atrás; braço próximo (claro) à frente, passando por cima da camiseta.
6. Amortecimento: perna distante dobrada embaixo do corpo, corpo no ponto mais baixo; perna próxima passando por trás.
7. Passagem: perna distante reta apoiada; joelho da perna próxima subindo à frente.
8. Voo: os dois pés fora do chão; perna distante esticada para trás, joelho da perna próxima alto à frente; corpo no ponto mais alto.
Os quadros 5 a 8 NÃO podem ser cópia dos quadros 1 a 4: neles o lado claro e o lado escuro trocam de posição."""),
    "mini_run": dict(
        refs=["sheet_mini_green.png", "art-src/mini_run_frontback.png", "art-src/mini_actions.png"],
        about="Imagens 1 e 2: o Mini Quiabo de frente e de costas, com as proporções dele. Imagem 3: folha de ações do Mini Quiabo; os quadros 3 e 4 (atacando) mostram como ele é DE PERFIL, com o corpo e as pernas no tamanho certo.",
        ask="""Folha: Mini Quiabo CORRENDO, vista de perfil virado para a direita (igual aos quadros 3 e 4 da imagem 3), ciclo de 8 quadros.
PROPORÇÕES: as do Mini Quiabo das referências: corpo de quiabo gordinho e arredondado, pernas curtas, braços curtinhos, mocassins marrons grandes, óculos escuros vistos de lado. Sem boné e sem roupa. Não alongue o corpo nem as pernas.
MOVIMENTO: 1 contato com a perna próxima à frente; 2 amortecimento, corpo mais baixo e um pouco amassado; 3 passagem com o joelho distante subindo; 4 voo, os dois pés fora do chão, corpo esticado; 5 a 8 iguais com as pernas trocadas. Passinhos curtos e rápidos com quique alegre, braços balançando.
A perna e o braço do lado distante ficam um pouco mais escuros (sombreados) e trocam de lado nos quadros 5 a 8. Mesmo tamanho e mesma expressão sorridente em TODOS os quadros. Nenhum quadro de frente."""),
    "mini_run_frontback": dict(
        refs=["sheet_mini_green.png", "art-src/mini_run_frontback.png"],
        about="Imagem 1: o Mini Quiabo. Imagem 2: uma versão anterior desta mesma folha: copie o personagem, as proporções e as poses, mas os SAPATOS dela estão errados (sola aparecendo de frente e fivela aparecendo de costas); corrija como explicado abaixo.",
        ask="""Folha: Mini Quiabo CORRENDO de frente e de costas, 8 quadros.
Linha de cima, correndo na direção da câmera (de frente, 4 quadros em loop):
1. Pé do lado esquerdo da imagem à frente (mais baixo e um pouco maior), braço do lado direito à frente.
2. Passagem: pernas juntas, corpo no ponto mais alto.
3. Pé do lado direito da imagem à frente, braço do lado esquerdo à frente.
4. Passagem: pernas juntas, corpo no ponto mais alto.
Linha de baixo, correndo para longe da câmera (de costas), na mesma sequência: pé esquerdo levantado para trás, passagem, pé direito levantado para trás, passagem.

ORIENTAÇÃO DOS SAPATOS (o mais importante desta folha):
- Linha de cima (correndo NA DIREÇÃO da câmera): o pé que avança para a câmera mostra a PARTE DE CIMA do mocassim, com a fivela dourada e a ponta virada para a câmera; a sola NÃO aparece nesse pé. O pé de trás fica menor, mais alto e quase escondido atrás da perna, mostrando só o calcanhar levantado.
- Linha de baixo (correndo PARA LONGE da câmera, de costas): o pé que fica para trás, levantado na direção da câmera, mostra a SOLA escura e o calcanhar; a fivela NÃO aparece. O pé apoiado mostra só a parte de trás do mocassim (o calcanhar), sem fivela."""),
    "hero_run_frontback": dict(
        refs=["ref_quiabo.png", "hero_run_frontback.png"],
        about="Imagem 1: ficha de referência do Quiabo Mocassim. Imagem 2: uma versão anterior desta mesma folha: copie o personagem, as proporções e as poses, mas no quadro 3 o sapato da frente mostra a sola, o que está errado; corrija como explicado abaixo.",
        ask="""Folha: Quiabo Mocassim CORRENDO de frente e de costas, 8 quadros.
Linha de cima, correndo na direção da câmera (de frente, 4 quadros em loop):
1. Pé do lado esquerdo da imagem à frente (mais baixo e um pouco maior), braço do lado direito à frente.
2. Passagem: pernas juntas, corpo no ponto mais alto.
3. Pé do lado direito da imagem à frente, braço do lado esquerdo à frente.
4. Passagem: pernas juntas, corpo no ponto mais alto.
Linha de baixo, correndo para longe da câmera (de costas, aparecem a nuca e a parte de trás do boné), na mesma sequência: pé esquerdo levantado para trás, passagem, pé direito levantado para trás, passagem.

ORIENTAÇÃO DOS SAPATOS (o mais importante desta folha):
- Linha de cima (correndo NA DIREÇÃO da câmera): o pé que avança para a câmera mostra a PARTE DE CIMA do mocassim, com a fivela dourada e a ponta virada para a câmera; a sola NÃO aparece nesse pé. O pé de trás fica menor, mais alto e quase escondido atrás da perna, mostrando só o calcanhar levantado.
- Linha de baixo (correndo PARA LONGE da câmera, de costas): o pé que fica para trás, levantado na direção da câmera, mostra a SOLA escura e o calcanhar; a fivela NÃO aparece. O pé apoiado mostra só a parte de trás do mocassim (o calcanhar), sem fivela."""),
    "mini_run_front": dict(
        refs=["art-gen/ref_mini_standing.png", "art-gen/ref_hero_front_row.png"],
        cols=2, rows=2, aspect="1:1",
        about="Imagem 1: o Mini Quiabo de frente, parado: é a aparência e as proporções (corpo gordinho, pernas curtas, mocassins marrons com fivela dourada vistos de cima). Imagem 2: outro personagem vindo na direção da câmera, usado SÓ como guia de como o sapato da frente aparece (o peito do pé com a fivela). Não copie o corpo nem as pernas longas da imagem 2.",
        ask="""Folha: Mini Quiabo trotando NA DIREÇÃO DA CÂMERA (de frente), ciclo de 4 quadros em grade 2x2 (quadros 1 e 2 em cima, 3 e 4 embaixo). Sem números nem texto.
1. Passo largo com o pé do lado ESQUERDO da imagem: esse pé pisa PLANO no chão, mais perto da câmera (um pouco mais baixo e maior), a ponta apontando para a câmera e o peito do pé com a fivela dourada bem visível. O outro pé fica atrás, levantado, quase todo escondido atrás da perna. Braço do lado direito à frente.
2. Pernas juntas e paralelas (sem cruzar), os dois mocassins planos lado a lado com as fivelas visíveis, corpo um pouco mais alto.
3. Igual ao 1, espelhado: o pé do lado DIREITO da imagem pisa plano à frente, fivela visível; o outro fica atrás escondido. Braço do lado esquerdo à frente.
4. Igual ao 2.
REGRA DOS SAPATOS: a sola (parte de baixo, escura) NÃO aparece em nenhum quadro. Os pés estão sempre planos, nunca com o calcanhar virado para a câmera nem com a ponta para cima.
Mesma expressão sorridente, óculos e tamanho em todos os quadros."""),
    "mini_actions": dict(
        refs=["sheet_mini_green.png"],
        about="Imagem 1: folha de referência do Mini Quiabo.",
        ask="""Folha: Mini Quiabo, 8 quadros de ações:
1. Parado de frente, braços ao lado do corpo, sorriso.
2. Comemorando no meio de um pulo, os dois punhos para cima, boca aberta.
3. Atacando, vista de lado: avançando com um soco, braço próximo esticado à frente, cara brava.
4. Atacando, vista de lado: soco com o outro braço, corpo inclinado à frente.
5. Escalando (visto de costas): braço do lado direito da imagem esticado para cima agarrando, perna do lado esquerdo dobrada para cima.
6. Escalando (visto de costas): braço do lado esquerdo esticado para cima, perna do lado direito dobrada para cima.
7. Arremessado no ar: corpo inclinado, braços e pernas abertos, boca aberta de susto.
8. Nocauteado: deitado de costas, óculos tortos, língua de fora."""),
    "maxixe_walk_side": dict(
        refs=["sheet_maxixe.png", "art-src/maxixe_walk_front.png", "hero_walk.png"],
        about="Imagem 1 e imagem 2: o Maxixe e as PROPORÇÕES dele (corpo oval grande, pernas curtas e grossas, pés escuros arredondados). Imagem 3: folha de outro personagem andando, usada SÓ como guia da sequência de passos.",
        ask="""Folha: Maxixe ANDANDO de perfil, virado para a direita, ciclo de 8 quadros.
PROPORÇÕES (o mais importante): exatamente as das imagens 1 e 2: corpo oval espinhento grande, pernas CURTAS e grossas (bem mais curtas que o corpo), pés escuros arredondados, braços curtos. NÃO copie as pernas longas da imagem 3.
MOVIMENTO: passos curtos e bamboleados: 1 contato com a perna próxima à frente, 2 recuo, 3 passagem, 4 elevação, 5 a 8 iguais com as pernas trocadas. O corpo inclina um pouco para o lado do pé apoiado. Braços balançando soltos (nunca cruzados).
A perna e o braço do lado distante ficam um pouco mais escuros (sombreados). Mesma expressão brava, mesmo tamanho e mesmas cores em TODOS os quadros. Nenhum quadro de frente."""),
    "maxixe_walk_front": dict(
        refs=["sheet_maxixe.png"],
        about="Imagem 1: o Maxixe (aparência, de frente).",
        ask="""Folha: Maxixe ANDANDO na direção da câmera (de frente), ciclo de 8 quadros, sempre com a MESMA expressão brava da referência:
1. Pé do lado esquerdo da imagem à frente (mais baixo e um pouco maior), corpo inclinado para esse lado.
2. Passagem: pernas juntas, corpo um pouco mais alto.
3. Pé do lado direito da imagem à frente, corpo inclinado para esse lado.
4. Passagem: pernas juntas, corpo um pouco mais alto.
5 a 8: repetem 1 a 4 com o mesmo bamboleio.
Braços curtos balançando, mesmo tamanho e mesmas cores em todos os quadros."""),
    "maxixe_actions": dict(
        refs=["sheet_maxixe.png"],
        about="Imagem 1: folha de referência do Maxixe.",
        ask="""Folha: Maxixe, 8 quadros de ações, vista de lado salvo quando indicado:
1. Preparando o ataque: corpo recuado e encolhido, boca aberta mostrando os dentes serrilhados.
2. Mordida: corpo esticado avançando à frente, boca bem aberta.
3. Pulando em cima de alguém: no ar, braços abertos, cara de raiva.
4. Rindo de forma malvada, de frente, mão na barriga.
5. Levando um golpe: corpo amassado, espinhos arrepiados, olhos apertados.
6. Tonto, de frente: corpo inclinado, olhos girando.
7. Caindo nocauteado (meio da queda).
8. Nocauteado no chão, achatado, olhos em "X"."""),
    "boss_walk_roar": dict(
        refs=["sheet_boss_jilo.png"],
        about="Imagem 1: folha de referência do Jiló Rei.",
        ask="""Folha: Jiló Rei, 8 quadros, sempre de frente (levemente de 3/4), como na referência.
Linha de cima, ANDANDO na direção da câmera, passo pesado de chefão (4 quadros em loop): 1. pé do lado esquerdo da imagem pisando forte, corpo amassado de leve; 2. passagem, corpo mais alto; 3. pé do lado direito pisando forte; 4. passagem. Braços cruzados no peito, a capa balança de leve.
Linha de baixo, RUGINDO (4 quadros em sequência): 1. inspirando, corpo inclinado para trás, boca fechada; 2. começando o rugido, boca abrindo, punhos subindo; 3. rugido no máximo, boca enorme aberta, os dois punhos erguidos, corpo esticado; 4. terminando, boca ainda aberta, punhos descendo."""),
    "boss_actions": dict(
        refs=["sheet_boss_jilo.png"],
        about="Imagem 1: folha de referência do Jiló Rei.",
        ask="""Folha: Jiló Rei, 8 quadros de ataques e dano, de frente:
1. Agachado preparando um pulo pesado, corpo amassado.
2. No ar, pernas encolhidas, cara de raiva.
3. Aterrissando com tudo: corpo bem amassado e largo, pés afundados.
4. Voltando ao normal depois do pulo.
5. Sacudindo o corpo para derrubar quem está escalando nele: inclinado para o lado esquerdo da imagem, braços agitados.
6. Sacudindo para o lado direito da imagem.
7. Levando dano: coroa torta, olhos arregalados, corpo encolhido.
8. Cambaleando, quase derrotado, olhos em espiral."""),
    "merge_pieces": dict(
        refs=["sheet_slice_green.png", "sheet_mini_green.png", "ref_quiabo.png", "sheet_maxixe.png"],
        cols=5, rows=2,
        about="Imagens 1 a 4: referências da fatia de quiabo, do Mini Quiabo, do Quiabo Mocassim e do Maxixe.",
        ask="""Folha de 10 peças de um minijogo de fusão em que as peças caem numa panela e rolam umas sobre as outras. Cada peça é uma BOLINHA: silhueta redonda, preenchendo um círculo imaginário, com rosto. Todas do MESMO tamanho e de frente. Ordem de evolução:
1. Fatia de quiabo verde (igual à fatia da referência), sorriso leve.
2. Fatia amarela, feliz.
3. Fatia laranja, confiante.
4. Fatia rosa, muito feliz.
5. Fatia roxa, confiante.
6. Fatia turquesa, feliz.
7. Mini Quiabo encolhido como uma bola, comemorando (óculos e mocassins aparecendo).
8. Quiabo Mocassim encolhido como uma bola, fazendo sinal de paz (boné e óculos aparecendo).
9. Quiabo Lendário: o Quiabo Mocassim todo dourado e brilhante, encolhido como uma bola, com uma coroa pequena.
10. Maxixe invasor encolhido como uma bola espinhenta, cara de deboche."""),
    "merge_pot": dict(
        refs=[], aspect="2:3", rules=False,
        about="",
        ask="""Imagem vertical em estilo cartoon retrô anos 90 (contorno preto grosso, cores chapadas com uma sombra), fundo BRANCO liso, sem personagens e sem texto: uma PANELA grande de cozinha, de alumínio com cabos pretos dos lados, vista de frente e cortada ao meio em estilo desenho animado, para mostrar o interior vazio. A parede interna de trás aparece mais escura, o fundo da panela é reto e a borda da frente fica em primeiro plano. O interior ocupa quase toda a imagem, porque é ali que as peças caem. Chamas azuis pequenas embaixo da panela."""),
    # ---------------------------------------------------------------- scenery
    "scene_props": dict(
        refs=["sheet_props.png"], rules=False, aspect="3:2",
        about="Imagem 1: objetos do mesmo jogo, no estilo que deve ser seguido.",
        ask="""Folha de 6 objetos de cenário de um jogo de celular visto de cima em 3/4, em grade invisível de 3 colunas x 2 linhas, um objeto por célula, centralizado, sem encostar nas bordas. Fundo BRANCO liso. Estilo: cartoon retrô anos 90 igual às referências anexas (contorno preto grosso e uniforme, cores chapadas com uma sombra, brilho simples, luz de cima à esquerda). Sem texto, sem letras, sem números, sem personagens.
1. Portal AZUL: um portão retangular largo (mais largo que alto), moldura grossa dourada com colunas nas laterais e um arco em cima, e no meio um vidro azul brilhante translúcido, liso e vazio (vou escrever um número no centro).
2. Portal VERMELHO: o mesmo portão, com vidro vermelho e pequenos espinhos na moldura, cara de perigo.
3. Portal ROXO misterioso: o mesmo portão, com vidro roxo e estrelinhas, cara de surpresa.
4. Gaiola de madeira com barras de metal, vazia, vista de frente, com cadeado dourado.
5. Rolo de espinhos: um tronco de madeira deitado na horizontal (bem mais largo que alto), cheio de espinhos de metal prateados em volta.
6. Faixa de chegada quadriculada preto e branco, esticada na horizontal entre dois postes."""),
    "portals": dict(
        refs=["sheet_props.png", "art-src/scene_props.png"], rules=False, aspect="16:9",
        about="Imagem 1: referência de estilo. Imagem 2: os portais que já fiz (linha de cima): copie a moldura dourada e os vidros, mas no formato pedido abaixo.",
        ask="""3 portais lado a lado em uma linha (3 colunas iguais), cada um bem LARGO e BAIXO, com proporção de uns 2 de largura para 1 de altura, como uma janela panorâmica ou um pórtico de corrida: moldura dourada grossa retangular com cantos arredondados, sem arco alto em cima, e no meio um vidro brilhante liso e vazio (vou escrever um número no centro). Vista de frente, levemente de cima. Fundo BRANCO liso. """ + STYLE + """
1. Vidro AZUL.
2. Vidro VERMELHO, com pequenos espinhos na moldura.
3. Vidro ROXO com estrelinhas."""),
    "floor_roxo": dict(refs=["sheet_props.png"], rules=False, aspect="1:1", about="Imagem 1: referência de estilo.",
        ask="Textura de CHÃO vista de cima, que se repete sem emenda, para o fundo de um jogo. Base roxa escura (#2a1440) com formas geométricas anos 90 estilo Memphis pequenas e espaçadas: triângulos, círculos, zigue-zagues e pontinhos em roxo um pouco mais claro e poucos detalhes amarelos, rosa e turquesa bem discretos. Baixo contraste, porque personagens vão andar por cima. Plano, sem perspectiva, sem sombras, sem objetos, sem texto."),
    "floor_noite": dict(refs=["sheet_props.png"], rules=False, aspect="1:1", about="Imagem 1: referência de estilo.",
        ask="Textura de CHÃO vista de cima, que se repete sem emenda: asfalto de rua azul-noite escuro (#0f1838) com faixas e pequenos detalhes neon rosa e turquesa bem discretos, estilo anos 90. Baixo contraste, porque personagens vão andar por cima. Plano, sem perspectiva, sem sombras, sem objetos, sem texto."),
    "floor_verde": dict(refs=["sheet_props.png"], rules=False, aspect="1:1", about="Imagem 1: referência de estilo.",
        ask="Textura de CHÃO vista de cima, que se repete sem emenda: chão de feira livre em verde-escuro (#0f2c1c), ladrilhos irregulares com pequenas folhas e sementinhas espalhadas em verde um pouco mais claro e detalhes amarelos discretos, estilo cartoon anos 90. Baixo contraste, porque personagens vão andar por cima. Plano, sem perspectiva, sem objetos, sem texto."),
    "floor_vinho": dict(refs=["sheet_props.png"], rules=False, aspect="1:1", about="Imagem 1: referência de estilo.",
        ask="Textura de CHÃO vista de cima, que se repete sem emenda: piso de salão de castelo vinho escuro (#360d1c), lajotas de pedra com rejunte e pequenos detalhes dourados discretos, estilo cartoon anos 90. Baixo contraste, porque personagens vão andar por cima. Plano, sem perspectiva, sem objetos, sem texto."),
    "walls": dict(refs=["sheet_props.png"], rules=False, aspect="3:2", about="Imagem 1: referência de estilo.",
        ask="""4 faixas VERTICAIS lado a lado (4 colunas iguais, ocupando toda a altura da imagem), cada uma é a lateral de um corredor vista de cima e se repete sem emenda na vertical. Estilo: cartoon retrô anos 90 igual às referências anexas (contorno preto grosso e uniforme, cores chapadas com uma sombra, brilho simples, luz de cima à esquerda). Sem texto, sem letras, sem números, sem personagens.
1. Muro de tijolos roxo-escuro com plantinhas.
2. Muro de rua azul-noite com grafites neon discretos.
3. Cerca viva verde-escura com caixotes de feira.
4. Parede de castelo vinho com tochas.
Cores escuras e baixo contraste, sem texto."""),
    "castle": dict(refs=["sheet_boss_jilo.png", "sheet_props.png"], rules=False, aspect="16:9", about="Imagem 1: o chefão Jiló Rei (para o clima). Imagem 2: referência de estilo.",
        ask="Muralha de castelo vista de frente, bem larga e baixa: ameias no topo, pedras vinho e roxo escuro, um portão fechado no meio, três bandeiras vermelhas e douradas com a coroa do Jiló Rei. Fundo BRANCO liso. " + STYLE),
    "kitchen": dict(refs=["sheet_props.png"], rules=False, aspect="9:16", about="Imagem 1: referência de estilo.",
        ask="Fundo vertical de uma cozinha retrô anos 90 vista de frente: parede de azulejos roxos e rosados, prateleiras com potes e temperos nas laterais, fogão no centro embaixo vazio (uma panela será colocada por cima no jogo). Centro da imagem mais vazio e um pouco mais escuro. " + STYLE),
}


def prompt_for(name: str) -> str:
    j = JOBS[name]
    parts = []
    if j.get("rules", True):
        parts.append(RULES.format(cols=j.get("cols", 4), rows=j.get("rows", 2)))
    if j["about"]:
        parts.append(j["about"])
    parts.append(j["ask"])
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job", nargs="?")
    ap.add_argument("--tries", type=int, default=1)
    ap.add_argument("--size", default="1K")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--extra", default="", help="extra instruction appended to the request")
    ap.add_argument("--model", default=None, help="override the model (e.g. gemini-3-pro-image)")
    a = ap.parse_args()
    if a.list or not a.job:
        print("\n".join(JOBS))
        return
    j = JOBS[a.job]
    refs = [HERE.parent / r if r.startswith(("art-src/", "art-gen/")) else SPRITES / r for r in j["refs"]]
    for r in refs:
        if not r.exists():
            sys.exit(f"missing reference {r}")
    for k in range(a.tries):
        out = GEN / f"{a.job}_{time.strftime('%H%M%S')}_{k + 1}.png"
        prompt = prompt_for(a.job) + ("\n\n" + a.extra if a.extra else "")
        kw = {"model": a.model} if a.model else {}
        generate(prompt, refs, out, aspect=j.get("aspect", "3:2"), size=a.size, job=a.job, **kw)


if __name__ == "__main__":
    main()
