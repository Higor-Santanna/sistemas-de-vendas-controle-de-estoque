"""
Sistema de vendas com controle de estoque (orientação a objetos).
Contém: Produto, ClientePF/ClientePJ, ItemPedido, Pedido, Pagamento (Pix/Cartao), CupomDesconto
Exceções próprias e demonstração no bloco __main__.
"""
from __future__ import annotations #Permite usar tipos (anotações) que referenciam classes definidas mais abaixo no arquivo sem precisar colocar strings. Ajuda a typing ser mais simples.
from dataclasses import dataclass, field
from typing import List, Optional #Permite declarar tipos: lista de coisas (List[...]) e valores opcionais (Optional[...]).
from abc import ABC, abstractmethod #Usado para criar classes abstratas (contratos que outras classes devem implementar).
from enum import Enum, auto #Para criar conjuntos nomeados de valores (ex.: estados do pedido).


# --- Exceções específicas Erros---
class InvalidProductError(ValueError): #Erro quando o porduto é inválido
    pass

class InvalidItemError(ValueError): #Erro para a quantidade de item inválidas
    pass

class EstoqueInsuficienteError(Exception): #Erro custom que guarda product_code, requested, available e tem uma mensagem legível (usada quando falta estoque).
    def __init__(self, product_code: str, requested: int, available: int):
        super().__init__(
            f"Estoque insuficiente para produto {product_code}: solicitado {requested}, disponível {available}"
        )
        self.product_code = product_code
        self.requested = requested
        self.available = available

class PedidoEstadoError(Exception): #Erro quando se tenta fazer uma operação inválida no pedido (ex: finalizar um pedido já finalido)
    pass

class PagamentoError(Exception): #Erro quando pagamento falha
    pass


# --- Entidades ---
@dataclass
class Produto: #cria um contructor com os campos abaixo
    codigo: str
    nome: str
    preco: float
    quantidade_estoque: int

    def __post_init__(self):
        if self.preco < 0:
            raise InvalidProductError("Preço do produto não pode ser negativo.")
        if self.quantidade_estoque < 0 or not isinstance(self.quantidade_estoque, int):
            raise InvalidProductError("Quantidade em estoque deve ser inteiro >= 0.")

    def debitar_estoque(self, quantidade: int):
        if quantidade <= 0:
            raise ValueError("Quantidade para debitar deve ser > 0.")
        if quantidade > self.quantidade_estoque:
            raise EstoqueInsuficienteError(self.codigo, quantidade, self.quantidade_estoque)
        self.quantidade_estoque -= quantidade

    def creditar_estoque(self, quantidade: int):
        if quantidade <= 0:
            raise ValueError("Quantidade para creditar deve ser > 0.")
        self.quantidade_estoque += quantidade


# Clientes com herança
@dataclass
class Cliente(ABC):
    id: str
    nome: str

@dataclass
class ClientePF(Cliente):
    cpf: str

@dataclass
class ClientePJ(Cliente):
    cnpj: str


# Item do pedido
@dataclass
class ItemPedido:
    produto: Produto
    quantidade: int

    def __post_init__(self):
        if self.quantidade <= 0 or not isinstance(self.quantidade, int):
            raise InvalidItemError("Quantidade do item deve ser inteiro > 0.")


class EstadoPedido(Enum): #Controla o estado do pedido
    ABERTO = auto()
    FINALIZADO = auto()
    CANCELADO = auto()


# Polimorfismo de pagamento
class Pagamento(ABC): #Define a “interface”: todo pagamento deve implementar pagar(total) e retornar True se OK ou False se falhar (ou lançar erro).
    @abstractmethod
    def pagar(self, total: float) -> bool:
        ...

@dataclass
class PagamentoPix(Pagamento):
    # Para permitir testes determinísticos, aceitamos parâmetro opcional para forçar sucesso/falha
    forcar_sucesso: Optional[bool] = None

    def pagar(self, total: float) -> bool: #Método pagar: se forcar_sucesso for passado permite forçar sucesso/falha (útil em testes). Se None, o código apenas retorna True (simula pagamento bem-sucedido).
        if total < 0:
            raise PagamentoError("Total inválido para pagamento.")
        if self.forcar_sucesso is not None:
            return bool(self.forcar_sucesso)
        # Simular sucesso (padrão True)
        return True

@dataclass
class PagamentoCartao(Pagamento):
    # Também permite forçar sucesso/falha (ex.: autorização negada)
    forcar_sucesso: Optional[bool] = None
    parcelas: int = 1

    def pagar(self, total: float) -> bool: #pagar se forcar_sucesso for None simula sucesso também (no exemplo não implementamos gateway real).
        if total < 0:
            raise PagamentoError("Total inválido para pagamento.")
        if self.parcelas < 1:
            raise PagamentoError("Parcelas inválidas.")
        if self.forcar_sucesso is not None:
            return bool(self.forcar_sucesso)
        # Simular pequena chance de falha: para demonstração, consideramos sucesso.
        return True


# Bônus: Cupom de desconto percentual
@dataclass
class CupomDesconto:
    percentual: float  # 0-100

    def __post_init__(self):
        if self.percentual < 0 or self.percentual > 100:
            raise ValueError("Percentual do cupom deve estar entre 0 e 100.")

    def aplicar(self, total: float) -> float:
        if total < 0:
            raise ValueError("Total inválido para aplicar cupom.")
        desconto = total * (self.percentual / 100.0)
        return max(0.0, total - desconto)


# Pedido
@dataclass
class Pedido:
    cliente: Cliente
    itens: List[ItemPedido] = field(default_factory=list)
    estado: EstadoPedido = EstadoPedido.ABERTO
    cupom: Optional[CupomDesconto] = None

    def adicionar_item(self, item: ItemPedido):
        if self.estado != EstadoPedido.ABERTO:
            raise PedidoEstadoError("Só é possível adicionar itens a um pedido aberto.")
        # Se já existir o produto no pedido, somamos quantidades
        for it in self.itens:
            if it.produto.codigo == item.produto.codigo:
                it.quantidade += item.quantidade
                return
        self.itens.append(item)

    def remover_item(self, codigo_produto: str, quantidade: Optional[int] = None):
        if self.estado != EstadoPedido.ABERTO:
            raise PedidoEstadoError("Só é possível remover itens de um pedido aberto.")
        for it in list(self.itens):
            if it.produto.codigo == codigo_produto:
                if quantidade is None or quantidade >= it.quantidade:
                    self.itens.remove(it)
                else:
                    if quantidade <= 0:
                        raise ValueError("Quantidade para remoção deve ser > 0")
                    it.quantidade -= quantidade
                return
        raise InvalidItemError("Produto não encontrado no pedido.")

    def calcular_total_bruto(self) -> float:
        return sum(it.produto.preco * it.quantidade for it in self.itens)

    def calcular_total(self) -> float:
        bruto = self.calcular_total_bruto()
        if self.cupom:
            return self.cupom.aplicar(bruto)
        return bruto

    def finalizar(self, pagamento: Pagamento):
        if self.estado != EstadoPedido.ABERTO:
            raise PedidoEstadoError("Só é possível finalizar um pedido que esteja aberto.")

        total = self.calcular_total()

        # Validar estoque antes de debitar: verificar todos os itens primeiro
        for it in self.itens:
            if it.quantidade > it.produto.quantidade_estoque:
                raise EstoqueInsuficienteError(it.produto.codigo, it.quantidade, it.produto.quantidade_estoque)

        # Tentar processar pagamento
        sucesso = pagamento.pagar(total)
        if not sucesso:
            raise PagamentoError("Pagamento falhou. Pedido não finalizado.")

        # Se pagamento ok, debitar estoques
        for it in self.itens:
            it.produto.debitar_estoque(it.quantidade)

        self.estado = EstadoPedido.FINALIZADO
        return True

    def cancelar(self):
        if self.estado != EstadoPedido.ABERTO:
            raise PedidoEstadoError("Só é possível cancelar um pedido que esteja aberto.")
        self.estado = EstadoPedido.CANCELADO


# --- Demonstração / tests simples ---
if __name__ == "__main__":
    # Criar produtos
    p1 = Produto(codigo="P001", nome="Caneta", preco=2.5, quantidade_estoque=100)
    p2 = Produto(codigo="P002", nome="Caderno", preco=15.0, quantidade_estoque=50)

    # Criar clientes
    cliente = ClientePF(id="C1", nome="João", cpf="123.456.789-00")

    # Criar pedido
    pedido = Pedido(cliente=cliente)
    pedido.adicionar_item(ItemPedido(produto=p1, quantidade=10))
    pedido.adicionar_item(ItemPedido(produto=p2, quantidade=2))

    print("Total bruto:", pedido.calcular_total_bruto())

    # Aplicar cupom ao pedido
    pedido.cupom = CupomDesconto(10)
    print("Total pedido com cupom:", pedido.calcular_total())

    # Tentar finalizar com pagamento Pix (forçando sucesso)
    pix = PagamentoPix(forcar_sucesso=True)
    sucesso = pedido.finalizar(pix)
    print("Finalizado com sucesso?", sucesso)
    print("Estado do pedido:", pedido.estado)
    print("Estoque p1:", p1.quantidade_estoque)
    print("Estoque p2:", p2.quantidade_estoque)

    # Tentar cancelar pedido finalizado -> deve dar erro
    try:
        pedido.cancelar()
    except Exception as e:
        print("Erro ao cancelar pedido finalizado:", type(e).__name__, e)

    # Criar um pedido onde falta estoque
    pedido2 = Pedido(cliente=cliente)
    pedido2.adicionar_item(ItemPedido(produto=p1, quantidade=1000))
    try:
        pedido2.finalizar(PagamentoPix(forcar_sucesso=True))
    except Exception as e:
        print("Erro ao finalizar pedido2 (estoque):", type(e).__name__, e)

    # Criar pedido e simular falha no pagamento
    pedido3 = Pedido(cliente=cliente)
    pedido3.adicionar_item(ItemPedido(produto=p2, quantidade=1))
    try:
        pedido3.finalizar(PagamentoCartao(forcar_sucesso=False))
    except Exception as e:
        print("Erro ao finalizar pedido3 (pagamento):", type(e).__name__, e)

    # Cancelar pedido aberto
    pedido4 = Pedido(cliente=cliente)
    pedido4.adicionar_item(ItemPedido(produto=p2, quantidade=1))
    pedido4.cancelar()
    print("Pedido4 estado após cancelar:", pedido4.estado)
