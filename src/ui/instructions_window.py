"""
Janela de instrucoes de uso do aplicativo Medidados.
"""
from typing import List, Tuple
import customtkinter as ctk

from src.core.config import COR_VAZAO, COR_FUNDO_DROP
from src.utils.helpers import resource_path


class InstructionsWindow(ctk.CTkToplevel):
    """
    Janela modal/secundaria com as instrucoes de uso do aplicativo Medidados.
    """

    def __init__(self, parent: ctk.CTk) -> None:
        """
        Inicializa a janela de instrucoes.

        Args:
            parent: Janela principal (AppAnalise).
        """
        super().__init__(parent)

        self.title("Instruções de Uso - Medidados")
        largura: int = 640
        altura: int = 640
        x: int = (self.winfo_screenwidth() // 2) - (largura // 2)
        y: int = (self.winfo_screenheight() // 2) - (altura // 2)
        self.geometry(f"{largura}x{altura}+{x}+{y}")
        self.minsize(520, 480)
        self.configure(fg_color="#F0F0F0")

        try:
            self.iconbitmap(resource_path("logo.ico"))
        except Exception:
            pass

        self._create_widgets()
        self.transient(parent)
        self.lift()
        self.focus_force()
        self.after(50, lambda: (self.lift(), self.focus_force()))

    def _create_widgets(self) -> None:
        """Cria e posiciona os widgets da tela de instrucoes."""
        # Cabeçalho
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(20, 10))

        ctk.CTkLabel(
            header,
            text="Instruções de Uso",
            font=("Arial", 24, "bold"),
            text_color=COR_VAZAO,
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text="Guia rápido para importar dados e navegar pelo dashboard",
            font=("Arial", 13),
            text_color="gray",
        ).pack(anchor="w", pady=(2, 0))

        # Area rolável com as seções
        scroll = ctk.CTkScrollableFrame(
            self,
            fg_color="white",
            corner_radius=12,
            border_width=1,
            border_color="#D9D9D9",
        )
        scroll.pack(fill="both", expand=True, padx=25, pady=10)

        secoes: List[Tuple[str, str]] = [
            (
                "1. Como carregar um arquivo",
                "• Clique em 'BUSCAR ARQUIVO MANUALMENTE' para selecionar uma planilha (.xlsx ou .xls) ou arquivo CSV (.csv).\n"
                "• Ou arraste e solte o arquivo diretamente na area tracejada da tela inicial.\n"
                "• O sistema identifica automaticamente o tipo e o modelo do medidor a partir do numero de serie.",
            ),
            (
                "2. Dashboard Principal",
                "• Grafico de linha: exibe a evolucao temporal de vazao, velocidade ou volume conforme o modelo do medidor.\n"
                "• Passe o mouse sobre o grafico para visualizar os valores exatos de cada instante.\n"
                "• Barra lateral: apresenta o resumo da campanha, periodo analisado, medias e totalizados.",
            ),
            (
                "3. Qualidade, Status e Anomalias",
                "• Os graficos de rosca mostram a distribuicao de qualidade do sinal e status hidraulico.\n"
                "• Quando disponivel, utilize os botoes de detalhamento ou anomalias para inspecionar ocorrencias especificas.",
            ),
            (
                "4. Dicas",
                "• Certifique-se de que o arquivo nao esteja aberto e bloqueado em outro programa antes de importar.\n"
                "• Voce pode fechar o dashboard a qualquer momento para retornar a tela inicial e carregar outro arquivo.",
            ),
        ]

        for titulo, corpo in secoes:
            card = ctk.CTkFrame(scroll, fg_color=COR_FUNDO_DROP, corner_radius=10)
            card.pack(fill="x", padx=10, pady=8)

            ctk.CTkLabel(
                card,
                text=titulo,
                font=("Arial", 15, "bold"),
                text_color=COR_VAZAO,
                anchor="w",
            ).pack(fill="x", padx=14, pady=(12, 4))

            ctk.CTkLabel(
                card,
                text=corpo,
                font=("Arial", 13),
                text_color="#222222",
                justify="left",
                anchor="w",
                wraplength=510,
            ).pack(fill="x", padx=14, pady=(0, 12))

        # Botao fechar
        ctk.CTkButton(
            self,
            text="FECHAR",
            command=self.destroy,
            height=42,
            width=180,
            font=("Arial", 13, "bold"),
            fg_color=COR_VAZAO,
        ).pack(pady=(8, 20))
