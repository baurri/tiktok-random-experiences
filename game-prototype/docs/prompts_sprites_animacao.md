# Folhas de animação para o ChatGPT

Uma conversa nova por personagem (mantém o traço mais fiel). Em cada conversa:

1. Anexe a referência indicada (estão em `assets/sprites/`).
2. Cole primeiro o bloco **Regras** e espere ele responder "Entendido".
3. Cole os pedidos daquele personagem, um por vez, e baixe cada imagem com o nome indicado.

Salve tudo em `assets/sprites/` com os nomes indicados e rode `..\.venv\Scripts\python tools\cut_all.py` (a partir de `game-prototype/`). Se uma folha sair errada, use o bloco **Correção** no fim.

---

## Regras (cole no início de TODA conversa)

```
Vou fazer um jogo de celular com o personagem da(s) imagem(ns) anexa(s). Preciso de FOLHAS DE ANIMAÇÃO quadro a quadro, fiéis a essa referência. Regras que valem para TODAS as imagens desta conversa:

PERSONAGEM
- Idêntico à referência anexa: mesmas proporções, mesmas cores, mesmas roupas e acessórios, mesmo traço. Não redesenhe nem "melhore" o personagem.

ESTILO
- Cartoon retrô anos 90 como na referência: contorno preto grosso e uniforme, cores chapadas com uma sombra (cel shading), brilho simples, luz vindo de cima à esquerda.
- Sem textura, sem degradê complexo, sem brilho/glow em volta do personagem.

FORMATO DA FOLHA
- PNG 1536x1024 com fundo TRANSPARENTE de verdade (não desenhe xadrez cinza simulando transparência).
- Grade invisível de 4 colunas x 2 linhas (8 células iguais), salvo quando eu pedir outra grade. Ordem de leitura: da esquerda para a direita, primeiro a linha de cima, depois a de baixo.
- Um quadro por célula, centralizado, sem encostar nas bordas da célula nem nos vizinhos. Não desenhe linhas de grade, moldura, números nem texto.

REGRAS DE ANIMAÇÃO (as mais importantes)
- O personagem tem EXATAMENTE o mesmo tamanho em todos os quadros da folha: mesma altura, mesma largura do corpo, mesma espessura de contorno.
- Ele fica no mesmo lugar, como numa esteira: não se desloca de um quadro para o outro. Os pés que estão no chão ficam na mesma altura da célula em todos os quadros (exceto quando o quadro pede pulo ou voo).
- Só mudam braços, pernas, a inclinação e o sobe-e-desce do corpo. Rosto, roupa e acessórios continuam iguais.
- Os ciclos (andar, correr) fecham em loop: o último quadro emenda no primeiro.
- Nada além do personagem: sem chão, sombra, poeira, linhas de movimento, suor, estrelinhas ou balões. Os efeitos eu coloco no jogo.
- "Vista de lado" = perfil de 3/4 virado para a DIREITA. "Perna próxima" = a mais perto da câmera; "perna distante" = a do outro lado.

Responda só "Entendido" e espere o primeiro pedido.
```

---

## Quiabo Mocassim

Anexar: `ref_quiabo.png` e `sheet_hero_1.png`

### 1. Correndo de lado → salvar como `hero_run.png`

Melhor numa conversa nova, anexando `hero_walk.png` (a folha de andar que saiu certa) e `ref_quiabo.png`.

```
Folha: Quiabo Mocassim CORRENDO, vista de lado, ciclo de 8 quadros. Use o personagem EXATAMENTE como na folha "andando" anexa (mesmas proporções, mesmo traço, mesmo tamanho), só que correndo. Como na folha andando, a perna e o braço do lado distante ficam um pouco mais escuros (sombreados), para dar para ver qual é qual. Corpo levemente inclinado para a frente, braços dobrados em ângulo reto, sempre o braço oposto à perna da frente. Sem brilho, halo ou sombra em volta do personagem.
1. Contato: perna próxima (clara) esticada à frente, calcanhar tocando o chão; perna distante (escura) atrás; braço distante (escuro) à frente, braço próximo (claro) atrás.
2. Amortecimento: perna próxima dobrada embaixo do corpo recebendo o peso, corpo no ponto mais baixo; perna distante passando por trás.
3. Passagem: perna próxima reta apoiada; joelho da perna distante subindo à frente.
4. Voo: os dois pés fora do chão; perna próxima esticada para trás, joelho da perna distante alto à frente; corpo no ponto mais alto.
5. Contato trocado: perna distante (escura) esticada à frente, perna próxima (clara) atrás; braço próximo (claro) à frente, passando por cima da camiseta.
6. Amortecimento: perna distante dobrada embaixo do corpo, corpo no ponto mais baixo; perna próxima passando por trás.
7. Passagem: perna distante reta apoiada; joelho da perna próxima subindo à frente.
8. Voo: os dois pés fora do chão; perna distante esticada para trás, joelho da perna próxima alto à frente; corpo no ponto mais alto.
Os quadros 5 a 8 NÃO podem ser cópia dos quadros 1 a 4: neles o lado claro e o lado escuro trocam de posição.
```

### 2. Andando de lado → salvar como `hero_walk.png`

```
Folha: Quiabo Mocassim ANDANDO, vista de lado, ciclo de 8 quadros. Andar descolado e relaxado: corpo ereto, passos médios, braços soltos balançando (braço oposto à perna da frente).
1. Contato: perna próxima à frente com o calcanhar tocando o chão; perna distante atrás na ponta do pé.
2. Recuo: perna próxima levemente dobrada recebendo o peso, corpo um pouco mais baixo.
3. Passagem: perna próxima reta apoiada, corpo no ponto mais alto; perna distante passando ao lado com o pé levantado.
4. Elevação: perna próxima indo para trás na ponta do pé; perna distante esticando à frente.
5. Contato: como o 1, com as pernas trocadas.
6. Recuo: como o 2, pernas trocadas.
7. Passagem: como o 3, pernas trocadas.
8. Elevação: como o 4, pernas trocadas.
```

### 3. Reações → salvar como `hero_actions.png`

```
Folha: Quiabo Mocassim, 8 quadros de reações, vista de frente levemente de 3/4 (como a pose "paz" da referência):
1. Parado, braços relaxados ao lado do corpo, sorriso. É a pose base.
2. Igual ao 1, mas inspirando: ombros um pouquinho mais altos e peito estufado (diferença pequena, para animar a respiração).
3. Agachado preparando um pulo: joelhos dobrados, braços para trás.
4. No ar comemorando: os dois punhos para cima, boca bem aberta.
5. Aterrissando: joelhos dobrados, braços abertos, sorrindo.
6. Levando um golpe: corpo jogado para trás, braços para o alto, careta de dor.
7. Caindo de costas, derrotado (meio da queda).
8. Deitado no chão, derrotado: óculos tortos, língua de fora.
```

### 4. Correndo de frente e de costas → salvar como `hero_run_frontback.png`

```
Folha: Quiabo Mocassim CORRENDO de frente e de costas, 8 quadros.
Linha de cima, correndo na direção da câmera (de frente, 4 quadros em loop):
1. Pé do lado esquerdo da imagem à frente (mais baixo e um pouco maior), braço do lado direito à frente.
2. Passagem: pernas juntas, corpo no ponto mais alto.
3. Pé do lado direito da imagem à frente, braço do lado esquerdo à frente.
4. Passagem: pernas juntas, corpo no ponto mais alto.
Linha de baixo, correndo para longe da câmera (de costas, 4 quadros em loop), na mesma sequência: pé esquerdo à frente, passagem, pé direito à frente, passagem. De costas aparecem a nuca, a parte de trás do boné e as solas dos mocassins.
```

---

## Mini Quiabo (a galera)

Anexar: `sheet_mini_green.png`

### 5. Correndo de lado → salvar como `mini_run.png`

```
Folha: Mini Quiabo CORRENDO, vista de lado, ciclo de 8 quadros. É a versão chibi da referência: corpo de quiabo baixinho e gordinho, sem boné e sem roupa, só os óculos escuros e os mocassins marrons. Pernas curtas, então os passos são curtos e rápidos, com um quique alegre; braços curtinhos balançando. A perna e o braço do lado distante ficam um pouco mais escuros (sombreados), e nos quadros 5 a 8 é a perna distante que vai à frente.
1. Contato: perna próxima à frente, calcanhar tocando o chão; braço distante à frente.
2. Amortecimento: perna próxima dobrada embaixo do corpo, corpo um pouco amassado e mais baixo.
3. Passagem: perna próxima reta; joelho da perna distante subindo à frente.
4. Voo: os dois pés fora do chão, corpo no ponto mais alto e um pouco esticado.
5. Contato: como o 1, com as pernas trocadas.
6. Amortecimento: como o 2, pernas trocadas.
7. Passagem: como o 3, pernas trocadas.
8. Voo: como o 4, pernas trocadas.
```

### 6. Correndo de frente e de costas → salvar como `mini_run_frontback.png`

```
Folha: Mini Quiabo CORRENDO de frente e de costas, 8 quadros.
Linha de cima, correndo na direção da câmera (de frente, 4 quadros em loop):
1. Pé do lado esquerdo da imagem à frente (mais baixo e um pouco maior), braço do lado direito à frente.
2. Passagem: pernas juntas, corpo no ponto mais alto.
3. Pé do lado direito da imagem à frente, braço do lado esquerdo à frente.
4. Passagem: pernas juntas, corpo no ponto mais alto.
Linha de baixo, correndo para longe da câmera (de costas, como na referência), na mesma sequência: pé esquerdo à frente, passagem, pé direito à frente, passagem.
```

### 7. Ações → salvar como `mini_actions.png`

```
Folha: Mini Quiabo, 8 quadros de ações:
1. Parado de frente, braços ao lado do corpo, sorriso.
2. Comemorando no meio de um pulo, os dois punhos para cima, boca aberta.
3. Atacando, vista de lado: avançando com um soco, braço próximo esticado à frente, cara brava.
4. Atacando, vista de lado: soco com o outro braço, corpo inclinado à frente.
5. Escalando (visto de costas): braço do lado direito da imagem esticado para cima agarrando, perna do lado esquerdo dobrada para cima.
6. Escalando (visto de costas): braço do lado esquerdo esticado para cima, perna do lado direito dobrada para cima.
7. Arremessado no ar: corpo inclinado, braços e pernas abertos, boca aberta de susto.
8. Nocauteado: deitado de costas, óculos tortos, língua de fora.
```

---

## Maxixe (inimigo)

Anexar: `sheet_maxixe.png`

### 8. Andando → salvar como `maxixe_walk.png`

```
Folha: Maxixe ANDANDO, 8 quadros. Andar bamboleado de vilão baixinho: o corpo oval inclina para o lado do pé que está apoiado, braços curtos balançando, cara sempre brava. Na linha de lado, a perna distante fica um pouco mais escura (sombreada).
Linha de cima, vista de lado (4 quadros em loop): 1. perna próxima à frente; 2. passagem com o corpo mais alto; 3. perna distante à frente; 4. passagem com o corpo mais alto.
Linha de baixo, andando na direção da câmera (de frente, 4 quadros em loop): 1. pé do lado esquerdo da imagem à frente; 2. passagem; 3. pé do lado direito à frente; 4. passagem.
```

### 9. Ações → salvar como `maxixe_actions.png`

```
Folha: Maxixe, 8 quadros de ações, vista de lado salvo quando indicado:
1. Preparando o ataque: corpo recuado e encolhido, boca aberta mostrando os dentes serrilhados.
2. Mordida: corpo esticado avançando à frente, boca bem aberta.
3. Pulando em cima de alguém: no ar, braços abertos, cara de raiva.
4. Rindo de forma malvada, de frente, mão na barriga.
5. Levando um golpe: corpo amassado, espinhos arrepiados, olhos apertados.
6. Tonto, de frente: corpo inclinado, olhos girando.
7. Caindo nocauteado (meio da queda).
8. Nocauteado no chão, achatado, olhos em "X".
```

---

## Jiló Rei (chefão)

Anexar: `sheet_boss_jilo.png`

### 10. Andando e rugindo → salvar como `boss_walk_roar.png`

```
Folha: Jiló Rei, 8 quadros, sempre de frente (levemente de 3/4), como na referência.
Linha de cima, ANDANDO na direção da câmera, passo pesado de chefão (4 quadros em loop): 1. pé do lado esquerdo da imagem pisando forte, corpo amassado de leve; 2. passagem, corpo mais alto; 3. pé do lado direito pisando forte; 4. passagem. Braços cruzados no peito, a capa balança de leve.
Linha de baixo, RUGINDO (4 quadros em sequência): 1. inspirando, corpo inclinado para trás, boca fechada; 2. começando o rugido, boca abrindo, punhos subindo; 3. rugido no máximo, boca enorme aberta, os dois punhos erguidos, corpo esticado; 4. terminando, boca ainda aberta, punhos descendo.
```

### 11. Ataques e dano → salvar como `boss_actions.png`

```
Folha: Jiló Rei, 8 quadros de ataques e dano, de frente:
1. Agachado preparando um pulo pesado, corpo amassado.
2. No ar, pernas encolhidas, cara de raiva.
3. Aterrissando com tudo: corpo bem amassado e largo, pés afundados.
4. Voltando ao normal depois do pulo.
5. Sacudindo o corpo para derrubar quem está escalando nele: inclinado para o lado esquerdo da imagem, braços agitados.
6. Sacudindo para o lado direito da imagem.
7. Levando dano: coroa torta, olhos arregalados, corpo encolhido.
8. Cambaleando, quase derrotado, olhos em espiral.
```

---

## Panela da Galera (bônus de fusão)

Anexar: `sheet_slice_green.png`, `sheet_mini_green.png`, `ref_quiabo.png` e `sheet_maxixe.png`

### 12. Peças da fusão → salvar como `merge_pieces.png`

```
Folha com OUTRA grade: 5 colunas x 2 linhas (10 células). São as peças de um minijogo de fusão em que as peças caem numa panela e rolam umas sobre as outras. Cada peça é uma BOLINHA: silhueta redonda, preenchendo um círculo imaginário, com rosto. Desenhe todas do MESMO tamanho (eu redimensiono no jogo) e de frente. Ordem de evolução:
1. Fatia de quiabo verde (igual à fatia da referência), sorriso leve.
2. Fatia amarela, feliz.
3. Fatia laranja, confiante.
4. Fatia rosa, muito feliz.
5. Fatia roxa, confiante.
6. Fatia turquesa, feliz.
7. Mini Quiabo encolhido como uma bola, comemorando (óculos e mocassins aparecendo).
8. Quiabo Mocassim encolhido como uma bola, fazendo sinal de paz (boné e óculos aparecendo).
9. Quiabo Lendário: o Quiabo Mocassim todo dourado e brilhante, encolhido como uma bola, com uma coroa pequena.
10. Maxixe invasor encolhido como uma bola espinhenta, cara de deboche.
```

### 13. A panela → salvar como `merge_pot.png`

```
Imagem VERTICAL 1024x1536, fundo transparente, sem personagens e sem texto: uma PANELA grande de cozinha, de alumínio com cabos pretos dos lados, vista de frente e cortada ao meio em estilo desenho animado, para mostrar o interior vazio. A parede interna de trás aparece mais escura, o fundo da panela é reto e a borda da frente fica em primeiro plano. O interior ocupa quase toda a imagem, porque é ali que as peças caem. Chamas azuis pequenas embaixo da panela.
```

---

## Correção (se uma folha sair errada)

```
Essa folha saiu com problema: [descreva, ex.: "o personagem muda de tamanho entre os quadros" / "o quadro 4 está diferente da referência" / "o fundo não ficou transparente"]. Refaça a MESMA folha seguindo as regras: personagem idêntico à referência, exatamente do mesmo tamanho nos 8 quadros, pés na mesma altura, fundo transparente de verdade, sem efeitos e sem texto.
```
