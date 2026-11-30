# Segurança

O servidor opera em 127.0.0.1 e valida Host e Origin. A senha administrativa é protegida com scrypt e sal aleatório. Sessões têm expiração de oito horas e cookie HttpOnly com SameSite Strict. O banco armazena hashes dos tokens. A SPA aplica Content Security Policy. CSV e Excel protegem contra interpretação de fórmulas. HTML importado é analisado como texto local e não é renderizado nem executado. O agendador utiliza a caixa de entrada local e valida caminhos e tamanho de arquivo.

A operação presume uma conta Windows de confiança com acesso restrito à pasta de dados. O SQLite fica em claro, inclusive em backup e exportações. A verificação do manifesto detecta corrupção acidental e não autentica a origem do backup. O primeiro acesso deve ser feito pelo operador. Ainda faltam limitação persistente de tentativas de login, revisão independente e teste de penetração. Não exponha o servidor por proxy, encaminhamento de portas ou túnel.
