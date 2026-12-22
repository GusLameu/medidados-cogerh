"""
Modulo principal da interface grafica do usuario (GUI) para o aplicativo Medidados.
"""
from datetime import datetime
from typing import Any, Dict, Optional, Tuple
import pandas as pd
import customtkinter as ctk
import tkinter as tk
from tkinter import TclError, filedialog, messagebox
from tkinterdnd2 import TkinterDnD, DND_FILES
import threading
import tempfile
import os

from src.services.api_client import fetch_medidor_data, get_medidor_serial_map
from src.services.data_processing import DataProcessingService
from src.services.medidor_lookup import MedidorLookupService
from src.utils.helpers import resource_path
from src.ui.dashboard_window import DashboardWindow
from src.ui.instructions_window import InstructionsWindow
from src.ui.components.confirmation_dialog import ConfirmationDialog, DialogResult
from src.core.config import COR_VAZAO, COR_FUNDO_DROP, MAPA_COLUNAS, ColumnMapping
from src.utils.logger import get_logger


logger = get_logger(__name__)


# Tipo para informacoes do medidor
MedidorInfo = Tuple[str, str, str]  # (tipo, modelo, local)


class AppAnalise(ctk.CTk, TkinterDnD.DnDWrapper):
    """
    Classe principal da aplicacao GUI Medidados.
    
    Gerencia a tela inicial, selecao/arrasto de arquivos e inicia o dashboard.
    
    Attributes:
        medidor_lookup_service: Servico de lookup de medidores.
        data_processing_service: Servico de processamento de dados.
        btn_manual: Botao de busca manual de arquivo.
        frame_drop: Frame para drag-and-drop de arquivos.
    """
    
    def __init__(self) -> None:
        """
        Inicializa a aplicacao, configura a janela principal e os widgets.
        """
        super().__init__()

        self._is_closing: bool = False
        self._temp_files: set[str] = set()
        self._instructions_window: Optional[InstructionsWindow] = None
        self.protocol("WM_DELETE_WINDOW", self.close_application)
        
        # Configurar tema
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        # Configurar drag-and-drop
        self.TkdndVersion = TkinterDnD._require(self)
        
        # Configurar janela
        self.title("Medidados")
        largura: int = 680
        altura: int = 820
        x: int = (self.winfo_screenwidth() // 2) - (largura // 2)
        y: int = (self.winfo_screenheight() // 2) - (altura // 2)
        self.geometry(f"{largura}x{altura}+{x}+{y}")
        self.configure(fg_color="#F0F0F0")
        
        # Tentar definir icone
        try:
            self.iconbitmap(resource_path("logo.ico"))
        except Exception:
            pass
        
        # Configurar drag-and-drop
        self.drop_target_register(DND_FILES)
        self.dnd_bind('<<Drop>>', self.soltar_arquivo)
        
        # Criar widgets
        self._create_widgets()
        
        # Inicializar servicos
        self.medidor_lookup_service: MedidorLookupService = MedidorLookupService()
        self.data_processing_service: DataProcessingService = DataProcessingService()
        self._oracle_serial_map: Optional[dict[str, str]] = None
        self._medidor_opcoes_map: dict[str, str] = {}
        self._bacia_opcoes: list[str] = ["Todas"]
        self._medidor_opcoes: list[str] = []
        self._selected_medidor: str = "Selecione um medidor..."
        self._dropdown_popup: Optional[ctk.CTkToplevel] = None
        self._populate_oracle_filters()
    
    def _create_widgets(self) -> None:
        """Cria e posiciona todos os widgets da interface."""
        # Titulo
        ctk.CTkLabel(
            self, 
            text="Medidados", 
            font=("Arial", 30, "bold"), 
            text_color=COR_VAZAO
        ).pack(pady=(28, 2))
        
        ctk.CTkLabel(
            self, 
            text="Sistema de Analise Tecnica", 
            font=("Arial", 13), 
            text_color="#6B7280"
        ).pack(pady=(0, 18))

        # Card principal: Consulta ao Banco de Dados Oracle
        self.frame_oracle: ctk.CTkFrame = ctk.CTkFrame(
            self,
            width=520,
            fg_color="#FFFFFF",
            border_width=1,
            border_color="#D6E0EA",
            corner_radius=12,
        )
        self.frame_oracle.pack(pady=(0, 14), padx=24, fill="x")

        ctk.CTkLabel(
            self.frame_oracle,
            text="Consultar Banco de Dados (Oracle)",
            font=("Arial", 15, "bold"),
            text_color=COR_VAZAO,
        ).pack(anchor="w", padx=18, pady=(14, 10))

        # Linha 1: Bacia e Tipo
        filtros_row = ctk.CTkFrame(self.frame_oracle, fg_color="transparent")
        filtros_row.pack(fill="x", padx=18, pady=(0, 8))
        filtros_row.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            filtros_row, text="Bacia Hidrográfica", font=("Arial", 11, "bold"), text_color="#4B5563"
        ).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ctk.CTkLabel(
            filtros_row, text="Tipo de Medidor", font=("Arial", 11, "bold"), text_color="#4B5563"
        ).grid(row=0, column=1, sticky="w", padx=(8, 0))

        self.combo_bacia = ctk.CTkComboBox(
            filtros_row,
            values=["Todas"],
            height=34,
            fg_color="#F8FAFC",
            border_color="#CBD5E1",
            text_color="#1E293B",
            button_color=COR_VAZAO,
            command=self._on_bacia_changed,
        )
        self.combo_bacia.set("Todas")
        self.combo_bacia.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(2, 0))
        self.combo_bacia._open_dropdown_menu = lambda: self._open_scrollable_dropdown(
            self.combo_bacia, self._bacia_opcoes, self._select_bacia
        )

        self.combo_tipo = ctk.CTkComboBox(
            filtros_row,
            values=["Todos"],
            height=34,
            fg_color="#F8FAFC",
            border_color="#CBD5E1",
            text_color="#1E293B",
            button_color=COR_VAZAO,
            command=self._on_tipo_changed,
        )
        self.combo_tipo.set("Todos")
        self.combo_tipo.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(2, 0))

        # Linha 2: Medidor (dropdown rolavel com altura limitada)
        medidor_frame = ctk.CTkFrame(self.frame_oracle, fg_color="transparent")
        medidor_frame.pack(fill="x", padx=18, pady=(0, 8))

        ctk.CTkLabel(
            medidor_frame, text="Medidor", font=("Arial", 11, "bold"), text_color="#4B5563"
        ).pack(anchor="w")

        self.combo_medidor = ctk.CTkComboBox(
            medidor_frame,
            values=["Selecione um medidor..."],
            height=34,
            fg_color="#F8FAFC",
            border_color="#CBD5E1",
            text_color="#1E293B",
            button_color=COR_VAZAO,
        )
        self.combo_medidor.set("Selecione um medidor...")
        self.combo_medidor.pack(fill="x", pady=(2, 0))
        self.combo_medidor._open_dropdown_menu = lambda: self._open_scrollable_dropdown(
            self.combo_medidor, self._medidor_opcoes, self._select_medidor
        )

        # Linha 3: Periodo (Data Inicial e Final) + Botao Carregar
        periodo_row = ctk.CTkFrame(self.frame_oracle, fg_color="transparent")
        periodo_row.pack(fill="x", padx=18, pady=(0, 16))
        periodo_row.grid_columnconfigure((0, 1), weight=1)
        periodo_row.grid_columnconfigure(2, weight=0)

        ctk.CTkLabel(
            periodo_row, text="Data Inicial (opcional)", font=("Arial", 11, "bold"), text_color="#4B5563"
        ).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ctk.CTkLabel(
            periodo_row, text="Data Final (opcional)", font=("Arial", 11, "bold"), text_color="#4B5563"
        ).grid(row=0, column=1, sticky="w", padx=(0, 10))

        self.entry_data_inicio = ctk.CTkEntry(
            periodo_row,
            placeholder_text="DD/MM/AAAA",
            height=36,
            fg_color="#F8FAFC",
            border_color="#CBD5E1",
            text_color="#1E293B",
        )
        self.entry_data_inicio.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(2, 0))

        self.entry_data_fim = ctk.CTkEntry(
            periodo_row,
            placeholder_text="DD/MM/AAAA",
            height=36,
            fg_color="#F8FAFC",
            border_color="#CBD5E1",
            text_color="#1E293B",
        )
        self.entry_data_fim.grid(row=1, column=1, sticky="ew", padx=(0, 10), pady=(2, 0))

        self.btn_carregar_oracle = ctk.CTkButton(
            periodo_row,
            text="CARREGAR DADOS",
            height=36,
            width=145,
            font=("Arial", 12, "bold"),
            fg_color=COR_VAZAO,
            command=self.carregar_do_oracle,
        )
        self.btn_carregar_oracle.grid(row=1, column=2, sticky="e", pady=(2, 0))

        # Divisor sutil para carga local
        ctk.CTkLabel(
            self,
            text="— ou carregue um arquivo local —",
            font=("Arial", 11),
            text_color="#9CA3AF",
        ).pack(pady=(2, 8))

        # Botao manual
        self.btn_manual: ctk.CTkButton = ctk.CTkButton(
            self, 
            text="BUSCAR ARQUIVO MANUALMENTE", 
            command=self.run_manual, 
            height=44, 
            width=380, 
            font=("Arial", 13, "bold"), 
            fg_color="#475569",
            hover_color="#334155",
        )
        self.btn_manual.pack(pady=(0, 12))
        
        # Frame de drop
        self.frame_drop: ctk.CTkFrame = ctk.CTkFrame(
            self, 
            width=450, 
            height=160, 
            fg_color=COR_FUNDO_DROP, 
            border_width=2, 
            border_color=COR_VAZAO, 
            corner_radius=20
        )
        self.frame_drop.pack(pady=10)
        self.frame_drop.pack_propagate(False)
        
        ctk.CTkLabel(
            self.frame_drop, 
            text="ARRASTE O ARQUIVO AQUI\n(Excel ou CSV)", 
            font=("Arial", 15, "bold"), 
            text_color=COR_VAZAO
        ).pack(expand=True)

        # Botao de instrucoes
        self.btn_instrucoes: ctk.CTkButton = ctk.CTkButton(
            self,
            text="INSTRUÇÕES DE USO",
            command=self.abrir_instrucoes,
            height=42,
            width=240,
            font=("Arial", 13, "bold"),
            fg_color="transparent",
            border_width=2,
            border_color=COR_VAZAO,
            text_color=COR_VAZAO,
            hover_color=COR_FUNDO_DROP,
        )
        self.btn_instrucoes.pack(pady=20)
        
        # Rodape
        ctk.CTkLabel(
            self, 
            text="v12.0 | Medidados\nGustavo Lopes Lameu\nGEMED", 
            font=("Arial", 10), 
            text_color="gray"
        ).pack(side="bottom", pady=15)
    
    def abrir_instrucoes(self) -> None:
        """Abre a janela de instrucoes de uso ou traz para frente se ja estiver aberta."""
        if self._instructions_window is not None and self._instructions_window.winfo_exists():
            self._instructions_window.lift()
            self._instructions_window.focus_force()
            return
        self._instructions_window = InstructionsWindow(self)

    def _set_processing_state(self, is_processing: bool) -> None:
        """
        Define o estado visual do botao de busca manual durante o processamento.
        
        Args:
            is_processing: True se estiver processando, False caso contrario.
        """
        if self.winfo_exists():
            estado: str = "disabled" if is_processing else "normal"
            texto: str = "PROCESSANDO DADOS..." if is_processing else "BUSCAR ARQUIVO MANUALMENTE"
            self.btn_manual.configure(state=estado, text=texto)
    
    def soltar_arquivo(self, event: Any) -> None:
        """
        Manipulador para evento de drop de arquivo.
        
        Args:
            event: Evento de drop com caminho do arquivo em event.data.
        """
        filepath: str = event.data.strip('{}')
        self.processar_caminho(filepath)
    
    def run_manual(self) -> None:
        """Abre dialogo de selecao de arquivo e processa o arquivo selecionado."""
        filepath: str = filedialog.askopenfilename(
            filetypes=[("Arquivos de Dados", "*.csv *.xlsx *.xls")]
        )
        if filepath:
            self.processar_caminho(filepath)
    
    def _populate_oracle_filters(self) -> None:
        """Popula os filtros de bacia, tipo e medidor a partir da planilha."""
        try:
            bacias = ["Todas"] + self.medidor_lookup_service.get_bacias()
            self._bacia_opcoes = bacias
            self.combo_bacia.configure(values=bacias)
            self.combo_bacia.set("Todas")
            self._on_bacia_changed("Todas")
        except Exception as exc:
            logger.warning(f"Nao foi possivel carregar filtros da planilha: {exc}")

    def _select_bacia(self, bacia: str) -> None:
        """Define a bacia selecionada e atualiza os filtros dependentes."""
        self.combo_bacia.set(bacia)
        self._close_dropdown_on_focus_out()
        self._on_bacia_changed(bacia)

    def _on_bacia_changed(self, bacia: str) -> None:
        """Atualiza os tipos de medidor e a lista de medidores ao trocar a bacia."""
        tipos = ["Todos"] + self.medidor_lookup_service.get_tipos(bacia=bacia)
        self.combo_tipo.configure(values=tipos)
        self.combo_tipo.set("Todos")
        self._update_medidor_options(bacia=bacia, tipo="Todos")

    def _on_tipo_changed(self, tipo: str) -> None:
        """Atualiza a lista de medidores ao trocar o tipo."""
        self._update_medidor_options(bacia=self.combo_bacia.get(), tipo=tipo)

    def _update_medidor_options(self, bacia: str, tipo: str) -> None:
        """Preenche o combo de medidores com base nos filtros selecionados."""
        df = self.medidor_lookup_service.filter_medidores(bacia=bacia, tipo=tipo)
        self._medidor_opcoes_map.clear()
        opcoes: list[str] = []
        for _, row in df.iterrows():
            serial = str(row.get("NUMERO_SERIE", "")).strip()
            local = str(row.get("LOCAL", "")).strip()
            if not serial or serial.lower() == "nan":
                continue
            label = f"{local} ({serial})" if local and local.lower() != "nan" else serial
            self._medidor_opcoes_map[label] = serial
            opcoes.append(label)

        if opcoes:
            self._medidor_opcoes = opcoes
            self._select_medidor(opcoes[0])
        else:
            self._medidor_opcoes = []
            self._select_medidor("Nenhum medidor encontrado")

    def _select_medidor(self, label: str) -> None:
        """Define o medidor selecionado e fecha o dropdown se estiver aberto."""
        self._selected_medidor = label
        self.combo_medidor.set(label)
        self._close_dropdown_on_focus_out()

    def _open_scrollable_dropdown(
        self,
        combo: ctk.CTkComboBox,
        opcoes: list[str],
        on_select_callback: Any,
    ) -> None:
        """Abre um dropdown rolável escuro com altura limitada para um CTkComboBox."""
        if self._dropdown_popup is not None and self._dropdown_popup.winfo_exists():
            self._dropdown_popup.destroy()
            self._dropdown_popup = None
            return

        if not opcoes:
            return

        popup = ctk.CTkToplevel(self)
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        self._dropdown_popup = popup

        x = combo.winfo_rootx()
        y = combo.winfo_rooty() + combo.winfo_height() + 2
        width = combo.winfo_width()
        visible_rows = min(8, max(2, len(opcoes)))
        height = visible_rows * 24 + 8
        popup.geometry(f"{width}x{height}+{x}+{y}")

        bg_dark = "#2B2B2B"
        hover_bg = "#1F538D"

        container = tk.Frame(popup, bg="#404040", bd=1, relief="solid", highlightthickness=0)
        container.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(container, orient="vertical")
        listbox = tk.Listbox(
            container,
            yscrollcommand=scrollbar.set,
            bg=bg_dark,
            fg="#FFFFFF",
            selectbackground=hover_bg,
            selectforeground="#FFFFFF",
            font=("Arial", 10),
            activestyle="none",
            bd=0,
            highlightthickness=0,
            exportselection=False,
        )
        scrollbar.config(command=listbox.yview)
        scrollbar.pack(side="right", fill="y")
        listbox.pack(side="left", fill="both", expand=True, padx=4, pady=4)

        listbox.insert(tk.END, *opcoes)

        hovered_index: list[Optional[int]] = [None]

        def on_motion(event: Any) -> None:
            idx = listbox.nearest(event.y)
            if idx != hovered_index[0]:
                if hovered_index[0] is not None:
                    listbox.itemconfig(hovered_index[0], bg=bg_dark)
                listbox.itemconfig(idx, bg=hover_bg)
                hovered_index[0] = idx

        def on_leave(_event: Any) -> None:
            if hovered_index[0] is not None:
                listbox.itemconfig(hovered_index[0], bg=bg_dark)
                hovered_index[0] = None

        def on_select(_event: Any) -> None:
            sel = listbox.curselection()
            if sel:
                on_select_callback(opcoes[sel[0]])

        listbox.bind("<Motion>", on_motion)
        listbox.bind("<Leave>", on_leave)
        listbox.bind("<<ListboxSelect>>", on_select)
        popup.bind("<FocusOut>", lambda _e: self._close_dropdown_on_focus_out())
        listbox.focus_set()

    def _close_dropdown_on_focus_out(self) -> None:
        """Fecha o dropdown quando o foco sai do popup."""
        if self._dropdown_popup is not None and self._dropdown_popup.winfo_exists():
            self._dropdown_popup.destroy()
            self._dropdown_popup = None

    @staticmethod
    def _validate_date_input(date_str: str, field_name: str) -> Optional[str]:
        """Valida data opcional no formato DD/MM/AAAA."""
        cleaned = date_str.strip()
        if not cleaned:
            return None
        try:
            datetime.strptime(cleaned, "%d/%m/%Y")
            return cleaned
        except ValueError as exc:
            raise ValueError(
                f"{field_name} inválida: '{cleaned}'. Use o formato DD/MM/AAAA."
            ) from exc

    def _create_temp_csv(self, df: pd.DataFrame) -> str:
        """Cria CSV temporário com nome único e permissões restritas, rastreando-o para limpeza."""
        fd, temp_path = tempfile.mkstemp(prefix="medidados_", suffix=".csv")
        try:
            with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as handle:
                df.to_csv(handle, index=False, sep=";")
        except Exception:
            try:
                os.remove(temp_path)
            except OSError:
                pass
            raise
        self._temp_files.add(temp_path)
        return temp_path

    def _cleanup_temp_file(self, path: str) -> None:
        """Remove um arquivo temporário criado pelo aplicativo, se existir."""
        if path not in self._temp_files:
            return
        self._temp_files.discard(path)
        try:
            os.remove(path)
        except OSError:
            pass

    def _cleanup_all_temp_files(self) -> None:
        """Remove todos os arquivos temporários ainda pendentes."""
        for path in list(self._temp_files):
            self._cleanup_temp_file(path)

    def carregar_do_oracle(self) -> None:
        """Busca os dados do medidor selecionado no Oracle e inicia a analise."""
        selecionado = self._selected_medidor
        serial_number = self._medidor_opcoes_map.get(selecionado)
        if not serial_number:
            messagebox.showwarning("Aviso", "Selecione um medidor valido para carregar.")
            return

        try:
            start_date = self._validate_date_input(self.entry_data_inicio.get(), "Data Inicial")
            end_date = self._validate_date_input(self.entry_data_fim.get(), "Data Final")
        except ValueError as exc:
            messagebox.showwarning("Data inválida", str(exc))
            return

        self._set_processing_state(True)

        def tarefa_oracle() -> None:
            temp_path: Optional[str] = None
            try:
                if self._oracle_serial_map is None:
                    self._oracle_serial_map = get_medidor_serial_map()

                table_name = self._oracle_serial_map.get(serial_number.strip())
                if not table_name:
                    raise ValueError(
                        f"Numero de serie '{serial_number}' nao encontrado nas tabelas do Oracle."
                    )

                df_oracle = fetch_medidor_data(
                    table_name,
                    start_date=start_date,
                    end_date=end_date,
                )
                if df_oracle.empty:
                    raise ValueError(
                        f"A tabela '{table_name}' nao possui registros no periodo informado."
                    )

                if "NUMEROSERIE_ATUAL" in df_oracle.columns:
                    df_oracle["NUMEROSERIE_ATUAL"] = df_oracle["NUMEROSERIE_ATUAL"].fillna(
                        serial_number
                    )

                temp_path = self._create_temp_csv(df_oracle)
                self.after(0, lambda p=temp_path: self.processar_caminho(p))
            except Exception as exc:
                if temp_path:
                    self._cleanup_temp_file(temp_path)
                logger.error(f"Erro ao carregar medidor do Oracle: {exc}", exc_info=True)
                self.after(0, lambda e=exc: self._show_oracle_error(e))

        threading.Thread(target=tarefa_oracle, daemon=True).start()

    def _show_oracle_error(self, exc: Exception) -> None:
        """Restaura o estado da interface e exibe erro amigável ao usuário."""
        self._set_processing_state(False)
        messagebox.showerror("Erro ao carregar do Oracle", str(exc))

    def processar_caminho(self, path: str) -> None:
        """
        Inicia a identificacao do arquivo em uma thread separada.
        
        Args:
            path: Caminho completo para o arquivo de dados.
        """
        self._set_processing_state(True)
        
        def tarefa_background() -> None:
            try:
                # 1. Extrair numero de serie
                serial_number: Optional[str] = self.data_processing_service.peek_serial_number(path)
                
                if not serial_number:
                    raise ValueError(
                        "Nao foi possivel extrair o numero de serie do arquivo. "
                        "Verifique o formato."
                    )
                
                # 2. Buscar informacoes do medidor
                medidor_info: Optional[MedidorInfo] = self.medidor_lookup_service.get_medidor_info(serial_number)
                
                if not medidor_info:
                    raise ValueError(
                        f"N�mero de s�rie '{serial_number}' n�o encontrado na base de medidores. "
                        "Verifique o arquivo 'Medidores - 2026.xlsx'."
                    )
                
                medidor_type: str
                medidor_model: str
                medidor_local: str
                medidor_type, medidor_model, medidor_local = medidor_info
                
                # 3. Calcular vazao media para exibicao no popup
                df_temp: pd.DataFrame = self.data_processing_service._load_raw_data(path)
                df_temp.columns = [str(col).strip().upper() for col in df_temp.columns]
                
                logger.info(f"Colunas detectadas no arquivo: {df_temp.columns.tolist()}")
                
                column_mapping: ColumnMapping = MAPA_COLUNAS.get(medidor_model.strip().upper(), {})
                
                if column_mapping:
                    logger.info(f"Aplicando mapeamento para {medidor_model}: {column_mapping}")
                    df_temp = df_temp.rename(columns=column_mapping)
                
                logger.info(f"Colunas apos mapeamento: {df_temp.columns.tolist()}")
                
                mean_flow: float = 0.0
                if 'Vazao' in df_temp.columns:
                    logger.info(f"Coluna 'Vazao' encontrada. Primeiros valores: {df_temp['Vazao'].head().tolist()}")
                    vazao_col: pd.Series = pd.to_numeric(
                        df_temp['Vazao'].astype(str).str.replace(',', '.'), 
                        errors='coerce'
                    )
                    logger.info(f"Valores apos conversao numerica: {vazao_col.head().tolist()}")
                    vazao_col = vazao_col.dropna()
                    mean_flow = vazao_col.mean() if not vazao_col.empty else 0.0
                    logger.info(f"Media de vazao calculada: {mean_flow}")
                else:
                    logger.warning("Coluna 'Vazao' NAO encontrada apos o mapeamento!")
                
                # 4. Chamar popup de confirmacao na thread principal
                self.after(
                    0, 
                    lambda: self._mostrar_confirmacao(
                        path, medidor_type, medidor_model, medidor_local, mean_flow
                    )
                )
                
            except Exception as e:
                self._cleanup_temp_file(path)
                logger.error(f"Erro no processamento: {e}")
                self.after(0, lambda: messagebox.showerror("Erro", str(e)))
                self.after(0, self._reset_interface)
        
        thread: threading.Thread = threading.Thread(target=tarefa_background, daemon=True)
        thread.start()
    
    def _mostrar_confirmacao(
        self, 
        path: str, 
        medidor_type: str, 
        medidor_model: str, 
        medidor_local: str, 
        mean_flow: float
    ) -> None:
        """
        Exibe dialogo de confirmacao com informacoes do medidor.
        
        Args:
            path: Caminho do arquivo de dados.
            medidor_type: Tipo do medidor.
            medidor_model: Modelo do medidor.
            medidor_local: Local de instalacao.
            mean_flow: Vazao media calculada.
        """
        dialog: ConfirmationDialog = ConfirmationDialog(
            self, medidor_type, medidor_model, medidor_local, mean_flow
        )
        self.wait_window(dialog)
        
        result: Optional[DialogResult] = dialog.get_result()
        
        if result and result[0]:  # Confirmado
            unit: Optional[str] = result[1]
            
            thread: threading.Thread = threading.Thread(
                target=self._tarefa_processamento_completo, 
                args=(path, medidor_model, medidor_type, unit), 
                daemon=True
            )
            thread.start()
        else:
            self._cleanup_temp_file(path)
            self._reset_interface()
    
    def _tarefa_processamento_completo(
        self, 
        path: str, 
        medidor_model: str, 
        medidor_type: str, 
        unit: Optional[str]
    ) -> None:
        """
        Processa dados completos e abre dashboard em thread separada.
        
        Args:
            path: Caminho do arquivo de dados.
            medidor_model: Modelo do medidor.
            medidor_type: Tipo do medidor.
            unit: Unidade de medida selecionada.
        """
        try:
            processed_df: pd.DataFrame = self.data_processing_service.process_medidor_data(
                path, medidor_model
            )
            
            self.after(
                0, 
                lambda: self._finalizar_carregamento(
                    processed_df, medidor_model, medidor_type, unit or "m�/h"
                )
            )
            
        except Exception as e:
            logger.error(f"Erro no processamento completo: {e}")
            self.after(0, lambda: messagebox.showerror("Erro no Processamento", str(e)))
            self.after(0, self._reset_interface)
        finally:
            self._cleanup_temp_file(path)
    
    def _finalizar_carregamento(
    self,
    df: pd.DataFrame,
    medidor_model: str,
    medidor_type: str,
    unit: str,
) -> None:
        """Abre o dashboard e restaura a importação quando apropriado."""
        if self._is_closing:
            return

        self.withdraw()

        dashboard = DashboardWindow(
            self,
            df,
            medidor_model,
            medidor_type,
            unit=unit,
        )

        self.wait_window(dashboard)

        # wait_window também retorna quando o programa inteiro é encerrado.
        # Nesse caso, não execute mais comandos Tk.
        if self._is_closing:
            return

        try:
            if not self.winfo_exists():
                return

            self.deiconify()
            self._reset_interface()
        except TclError:
            # Proteção adicional caso a janela tenha sido destruída
            # por outro caminho ainda não centralizado.
            return
    
    def _reset_interface(self) -> None:
        """
        Reseta a interface do usuario para o estado inicial apos o processamento.
        """
        if self.winfo_exists():
            self._set_processing_state(False)

    def close_application(self) -> None:
        """Encerra a aplicação sem deixar callbacks agendados ativos."""
        if self._is_closing:
            return

        self._is_closing = True
        self._cleanup_all_temp_files()

        # Neste ponto estamos encerrando a aplicação inteira.
        # Cancela callbacks pendentes antes de destruir os widgets.
        try:
            pending_callbacks = self.tk.call("after", "info")

            for callback_id in self.tk.splitlist(pending_callbacks):
                try:
                    self.after_cancel(callback_id)
                except TclError:
                    pass
        except TclError:
            pass

        # Solicita a saída do loop principal e destrói a árvore de widgets.
        try:
            self.quit()
        except TclError:
            pass

        try:
            self.destroy()
        except TclError:
            pass