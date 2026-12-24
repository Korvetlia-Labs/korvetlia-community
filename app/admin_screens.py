# SPDX-License-Identifier: MIT
"""Telas de autenticação local e administração (empresas, estrutura, usuários, perfis, auditoria)."""

from __future__ import annotations

from functools import partial

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout

from app.screens import BaseScreen
from app.theme import CURRENT, SPACE, TYPE
from app.ui import (
    BodyScroll,
    BrandLogo,
    ButtonRow,
    Card,
    FieldRow,
    SectionHeader,
    action_button,
    brand_logo_path,
    message_label,
    selector,
    text_input,
    wrap_label,
)

UNIT_CHOICES = (
    ("Unidade", "unit"),
    ("Departamento", "department"),
    ("Equipe", "team"),
    ("Divisão", "division"),
)


class LoginScreen(BoxLayout):
    """Autenticação local exibida quando existem usuários cadastrados."""

    def __init__(self, app, **kw):
        super().__init__(orientation="vertical", padding=dp(SPACE["xl"]), spacing=dp(SPACE["md"]), **kw)
        self.app = app
        if brand_logo_path() is not None:
            self.add_widget(BrandLogo(height=dp(132)))
        else:
            top = wrap_label("Korvetlia Community", bold=True, size=sp(TYPE["display"]), color=CURRENT["primary_text"])
            top.halign = "center"
            self.add_widget(top)
        self.scroll = BodyScroll()
        self.add_widget(self.scroll)
        card = Card()
        card.add_widget(SectionHeader("Entrar", "Sessão local neste computador. Nenhum dado sai da máquina."))
        self.user_inp = text_input("Usuário")
        self.pass_inp = text_input("Senha", password=True)
        self.user_inp.bind(on_text_validate=lambda *_: self.pass_inp.focus)
        self.pass_inp.bind(on_text_validate=lambda *_: self._login())
        card.add_widget(FieldRow("Usuário:", self.user_inp, label_share=0.28))
        card.add_widget(FieldRow("Senha:", self.pass_inp, label_share=0.28))
        card.add_widget(ButtonRow(action_button("Entrar", lambda *_: self._login(), primary=True)))
        self.msg = message_label(str(getattr(app, "_login_notice", "")))
        app._login_notice = ""
        card.add_widget(self.msg)
        self.scroll.body.add_widget(card)

    def _login(self):
        try:
            self.app.login_with_credentials(self.user_inp.text.strip(), self.pass_inp.text)
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
            self.pass_inp.text = ""


class AdminScreen(BaseScreen):
    """Administração local: empresa ativa, estrutura, usuários, perfis e auditoria."""

    def __init__(self, app, **kw):
        super().__init__(app, "Administração e permissões", **kw)
        self.selected_user = None
        self._companies: list[dict] = []
        self._roles: list[dict] = []
        self.msg = message_label()
        self.add(self.msg)
        self._build_bootstrap()
        self._build_active_company()
        self._build_company_form()
        self._build_structure()
        self._build_users()
        self._build_roles()
        self._build_audit()
        self.add(ButtonRow(action_button("Sair / bloquear sessão", lambda *_: self.app.logout())))
        self.on_show()

    # -- construção das seções -------------------------------------------------
    def _build_bootstrap(self):
        if self.app.services.auth.has_users():
            return
        card = Card()
        card.add_widget(
            SectionHeader("Primeiro administrador", "Instalação nova: crie o administrador local para ativar usuários e permissões.")
        )
        self.boot_user = text_input("Usuário (ex.: admin)")
        self.boot_name = text_input("Nome completo")
        self.boot_pass = text_input("Senha (mín. 8 caracteres)", password=True)
        card.add_widget(FieldRow("Usuário:", self.boot_user, label_share=0.30))
        card.add_widget(FieldRow("Nome:", self.boot_name, label_share=0.30))
        card.add_widget(FieldRow("Senha:", self.boot_pass, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Criar administrador", lambda *_: self._bootstrap(), primary=True)))
        self.add(card)

    def _build_active_company(self):
        card = Card()
        card.add_widget(SectionHeader("Empresa ativa", "Os dados exibidos e criados pertencem à empresa ativa da sessão."))
        self.company_active_label = wrap_label("", size=sp(13))
        card.add_widget(self.company_active_label)
        self.switch_spin = selector(text="(carregando…)")
        card.add_widget(FieldRow("Empresa:", self.switch_spin, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Trocar empresa ativa", lambda *_: self._switch_company(), primary=True)))
        self.add(card)

    def _build_company_form(self):
        card = Card()
        card.add_widget(SectionHeader("Empresas", "Cadastro de empresas para operação isolada por empresa."))
        self.comp_name = text_input("Nome da empresa")
        self.comp_doc = text_input("CNPJ/CPF (opcional)")
        card.add_widget(FieldRow("Nome:", self.comp_name, label_share=0.30))
        card.add_widget(FieldRow("Documento:", self.comp_doc, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Criar empresa", lambda *_: self._create_company(), primary=True)))
        self.companies_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.companies_label)
        self.setting_key = text_input("Chave (ex.: regime)")
        self.setting_value = text_input("Valor")
        card.add_widget(FieldRow("Config.:", self.setting_key, label_share=0.30))
        card.add_widget(FieldRow("Valor:", self.setting_value, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Salvar configuração da empresa ativa", lambda *_: self._save_company_setting())))
        self.settings_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.settings_label)
        self.add(card)

    def _build_structure(self):
        card = Card()
        card.add_widget(SectionHeader("Estrutura organizacional", "Filiais, departamentos, unidades e centros de custo da empresa ativa."))
        self.branch_name = text_input("Nome da filial")
        self.branch_code = text_input("Código da filial (opcional)")
        self.dept_name = text_input("Nome do departamento")
        self.unit_name = text_input("Nome da unidade organizacional")
        self.unit_kind = selector(text="Unidade", values=[label for label, _code in UNIT_CHOICES])
        self.cc_name = text_input("Nome do centro de custo")
        card.add_widget(FieldRow("Filial:", self.branch_name, label_share=0.30))
        card.add_widget(FieldRow("Código filial:", self.branch_code, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Criar filial", lambda *_: self._create_branch())))
        card.add_widget(FieldRow("Departamento:", self.dept_name, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Criar departamento", lambda *_: self._create_department())))
        card.add_widget(FieldRow("Unidade:", self.unit_name, label_share=0.30))
        card.add_widget(FieldRow("Tipo:", self.unit_kind, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Criar unidade", lambda *_: self._create_unit())))
        card.add_widget(FieldRow("Centro de custo:", self.cc_name, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Criar centro de custo", lambda *_: self._create_cost_center())))
        self.structure_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.structure_label)
        self.add(card)

    def _build_users(self):
        card = Card()
        card.add_widget(SectionHeader("Usuários locais", "Cadastro, ativação/desativação, redefinição de senha e sessões."))
        self.user_new_name = text_input("Nome completo")
        self.user_new_login = text_input("Usuário")
        self.user_new_email = text_input("E-mail (opcional)")
        self.user_new_pass = text_input("Senha inicial (mín. 8 caracteres)", password=True)
        self.user_role_spin = selector(text="(carregando…)", values=["(carregando…)"])
        self.user_company_spin = selector(text="(carregando…)", values=["(carregando…)"])
        card.add_widget(FieldRow("Nome:", self.user_new_name, label_share=0.30))
        card.add_widget(FieldRow("Usuário:", self.user_new_login, label_share=0.30))
        card.add_widget(FieldRow("E-mail:", self.user_new_email, label_share=0.30))
        card.add_widget(FieldRow("Senha:", self.user_new_pass, label_share=0.30))
        card.add_widget(FieldRow("Perfil:", self.user_role_spin, label_share=0.30))
        card.add_widget(FieldRow("Empresa:", self.user_company_spin, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Criar usuário", lambda *_: self._create_user(), primary=True)))
        self.reset_pass_inp = text_input("Nova senha para o usuário selecionado", password=True)
        card.add_widget(FieldRow("Nova senha:", self.reset_pass_inp, label_share=0.30))
        card.add_widget(
            ButtonRow(
                action_button("Redefinir senha", lambda *_: self._reset_password()),
                action_button("Ativar", lambda *_: self._set_active(True)),
                action_button("Desativar", lambda *_: self._set_active(False)),
                action_button("Revogar sessões", lambda *_: self._revoke_sessions()),
            )
        )
        self.users_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.users_box.bind(minimum_height=self.users_box.setter("height"))
        card.add_widget(self.users_box)
        self.add(card)

    def _build_roles(self):
        card = Card()
        card.add_widget(SectionHeader("Perfis e permissões", "Permissões no formato módulo:operação (ex.: crm:read, finance:write)."))
        self.role_name_inp = text_input("Nome do novo perfil")
        self.role_perms_inp = text_input("Permissões separadas por vírgula (ou *)")
        card.add_widget(FieldRow("Perfil:", self.role_name_inp, label_share=0.30))
        card.add_widget(FieldRow("Permissões:", self.role_perms_inp, label_share=0.30))
        card.add_widget(ButtonRow(action_button("Criar perfil", lambda *_: self._create_role(), primary=True)))
        self.roles_label = wrap_label("", size=sp(13), color=CURRENT["muted"])
        card.add_widget(self.roles_label)
        self.add(card)

    def _build_audit(self):
        card = Card()
        card.add_widget(SectionHeader("Auditoria", "Trilha somente inserção com ator, empresa, data/hora e hash encadeado."))
        self.audit_search = text_input("Pesquisar por entidade, ação, usuário ou detalhe…")
        card.add_widget(FieldRow("Busca:", self.audit_search, label_share=0.30))
        card.add_widget(
            ButtonRow(
                action_button("Consultar", lambda *_: self._load_audit(), primary=True),
                action_button("Verificar integridade", lambda *_: self._verify_audit()),
            )
        )
        self.audit_status = wrap_label("", size=sp(13))
        card.add_widget(self.audit_status)
        self.audit_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.audit_box.bind(minimum_height=self.audit_box.setter("height"))
        card.add_widget(self.audit_box)
        self.add(card)

    # -- carregamento -----------------------------------------------------------
    def on_show(self):
        self._reload()

    def _reload(self):
        org = self.app.services.organization
        auth = self.app.services.auth
        try:
            self._companies = org.list_companies()
        except Exception as exc:
            self._companies = []
            self.msg.text = f"Erro: {exc}"
        try:
            self._roles = auth.list_roles()
        except Exception:
            self._roles = []
        company_labels = [f"{c['name']} ({c['id'][:8]})" for c in self._companies] or ["(nenhuma empresa)"]
        self.switch_spin.values = company_labels
        if self.switch_spin.text not in company_labels:
            self.switch_spin.text = company_labels[0]
        self.user_company_spin.values = company_labels
        if self.user_company_spin.text not in company_labels:
            self.user_company_spin.text = company_labels[0]
        role_labels = [r["name"] for r in self._roles] or ["(sem perfis)"]
        self.user_role_spin.values = role_labels
        if self.user_role_spin.text not in role_labels:
            self.user_role_spin.text = role_labels[0]
        active_id = self.app.db.company_id()
        active = next((c for c in self._companies if c["id"] == active_id), None)
        self.company_active_label.text = (
            f"Empresa ativa: {active['name']} · identificador {active_id}" if active else f"Empresa ativa: {active_id}"
        )
        self.companies_label.text = (
            "Empresas: " + "; ".join(c["name"] for c in self._companies) if self._companies else "Nenhuma empresa cadastrada."
        )
        try:
            settings = org.list_company_settings(active_id)
            self.settings_label.text = "Configurações: " + ("; ".join(f"{s['key']}={s['value']}" for s in settings) or "nenhuma")
        except Exception as exc:
            self.settings_label.text = f"Configurações indisponíveis: {exc}"
        self._load_structure()
        self._load_users()
        self._load_roles()
        self._load_audit()

    def _load_structure(self):
        org = self.app.services.organization
        active_id = self.app.db.company_id()
        try:
            branches = org.list_branches(active_id)
            departments = org.list_departments(active_id)
            units = org.list_org_units(active_id)
            centers = self.app.services.finance.list_cost_centers()
            self.structure_label.text = (
                f"Filiais: {len(branches)} · Departamentos: {len(departments)} · "
                f"Unidades: {len(units)} · Centros de custo: {len(centers)}\n"
                f"Filiais: {', '.join(b['name'] for b in branches) or '—'}\n"
                f"Departamentos: {', '.join(d['name'] for d in departments) or '—'}\n"
                f"Unidades: {', '.join(u['name'] for u in units) or '—'}\n"
                f"Centros de custo: {', '.join(c['name'] for c in centers) or '—'}"
            )
        except Exception as exc:
            self.structure_label.text = f"Estrutura indisponível: {exc}"

    def _load_users(self):
        auth = self.app.services.auth
        self.users_box.clear_widgets()
        try:
            users = auth.list_users()
        except Exception as exc:
            self.users_box.add_widget(wrap_label(f"Usuários indisponíveis: {exc}", size=sp(12), color=CURRENT["muted"]))
            return
        if not users:
            self.users_box.add_widget(wrap_label("Nenhum usuário cadastrado.", size=sp(12), color=CURRENT["muted"]))
            return
        for u in users:
            mark = "✓ " if self.selected_user == u["id"] else ""
            status = "ativo" if u["active"] else "inativo"
            text = f"{mark}{u['username']} — {u['name']} · {u['role_name']} · {u['company_id']} · {status}"
            self.users_box.add_widget(action_button(text, partial(lambda *_x, user=u: self._select_user(user)), compact=True))

    def _load_roles(self):
        if not self._roles:
            self.roles_label.text = "Perfis indisponíveis."
            return
        lines = [f"{r['name']} ({'sistema' if r['is_system'] else 'personalizado'}): {', '.join(r['permissions'])}" for r in self._roles]
        self.roles_label.text = "\n".join(lines)

    def _load_audit(self):
        self.audit_box.clear_widgets()
        try:
            entries = self.app.services.audit.list_entries(search=self.audit_search.text.strip(), limit=30)
        except Exception as exc:
            self.audit_status.text = f"Auditoria indisponível: {exc}"
            return
        self.audit_status.text = f"{len(entries)} entrada(s) mais recentes."
        for e in entries[:20]:
            when = e["created_at"]
            actor = e.get("actor_username") or "sistema"
            self.audit_box.add_widget(
                wrap_label(
                    f"{when} · {actor} · {e['entity']}:{e['action']} ({str(e['entity_id'])[:8]})",
                    size=sp(12),
                    color=CURRENT["muted"],
                )
            )

    def _verify_audit(self):
        try:
            r = self.app.services.audit.verify_chain()
            self.audit_status.text = (
                f"Cadeia íntegra: {r['hashed']} entrada(s) verificada(s) de {r['entries']}."
                if r["ok"]
                else f"ALERTA: adulteração detectada na entrada {r['broken_at']}."
            )
        except Exception as exc:
            self.audit_status.text = f"Erro: {exc}"

    # -- ações -----------------------------------------------------------------
    def _active_company_id(self) -> str:
        return self.app.db.company_id()

    def _bootstrap(self):
        try:
            self.app.services.auth.bootstrap_admin(self.boot_user.text.strip(), self.boot_name.text.strip(), self.boot_pass.text)
            self.msg.text = "Administrador criado. Faça login para continuar."
            self.app.show_login()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _company_id_by_label(self, label: str) -> str | None:
        for c in self._companies:
            if f"{c['name']} ({c['id'][:8]})" == label:
                return c["id"]
        return None

    def _switch_company(self):
        target = self._company_id_by_label(self.switch_spin.text)
        if not target:
            self.msg.text = "Erro: selecione uma empresa válida."
            return
        try:
            self.app.switch_company(target)
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_company(self):
        try:
            self.app.services.organization.create_company(self.comp_name.text.strip(), document=self.comp_doc.text.strip())
            self.comp_name.text = ""
            self.comp_doc.text = ""
            self.msg.text = "Empresa criada."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _save_company_setting(self):
        try:
            self.app.services.organization.set_company_setting(
                self._active_company_id(), self.setting_key.text.strip(), self.setting_value.text.strip()
            )
            self.setting_key.text = ""
            self.setting_value.text = ""
            self.msg.text = "Configuração salva."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_branch(self):
        try:
            self.app.services.organization.create_branch(
                self._active_company_id(), self.branch_name.text.strip(), code=self.branch_code.text.strip()
            )
            self.branch_name.text = ""
            self.branch_code.text = ""
            self.msg.text = "Filial criada."
            self._load_structure()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_department(self):
        try:
            self.app.services.organization.create_department(self._active_company_id(), self.dept_name.text.strip())
            self.dept_name.text = ""
            self.msg.text = "Departamento criado."
            self._load_structure()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_unit(self):
        try:
            kind = dict((label, code) for label, code in UNIT_CHOICES).get(self.unit_kind.text, "unit")
            self.app.services.organization.create_org_unit(self._active_company_id(), self.unit_name.text.strip(), kind=kind)
            self.unit_name.text = ""
            self.msg.text = "Unidade criada."
            self._load_structure()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_cost_center(self):
        try:
            self.app.services.finance.create_cost_center(self.cc_name.text.strip())
            self.cc_name.text = ""
            self.msg.text = "Centro de custo criado."
            self._load_structure()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_user(self):
        try:
            role = next((r for r in self._roles if r["name"] == self.user_role_spin.text), None)
            company_id = self._company_id_by_label(self.user_company_spin.text)
            if not role:
                raise ValueError("selecione um perfil válido")
            if not company_id:
                raise ValueError("selecione uma empresa válida")
            self.app.services.auth.create_user(
                self.user_new_login.text.strip(),
                self.user_new_name.text.strip(),
                self.user_new_pass.text,
                role_id=role["id"],
                email=self.user_new_email.text.strip(),
                company_id=company_id,
            )
            self.user_new_name.text = ""
            self.user_new_login.text = ""
            self.user_new_email.text = ""
            self.user_new_pass.text = ""
            self.msg.text = "Usuário criado."
            self._load_users()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _select_user(self, user):
        self.selected_user = user["id"]
        self.msg.text = f"Usuário selecionado: {user['username']}"
        self._load_users()

    def _set_active(self, active: bool):
        if not self.selected_user:
            self.msg.text = "Selecione um usuário primeiro."
            return
        try:
            self.app.services.auth.set_user_active(self.selected_user, active)
            self.msg.text = "Usuário ativado." if active else "Usuário desativado e sessões revogadas."
            self._load_users()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _reset_password(self):
        if not self.selected_user:
            self.msg.text = "Selecione um usuário primeiro."
            return
        try:
            self.app.services.auth.reset_password(self.selected_user, self.reset_pass_inp.text)
            self.reset_pass_inp.text = ""
            self.msg.text = "Senha redefinida; sessões revogadas e troca exigida no próximo login."
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _revoke_sessions(self):
        if not self.selected_user:
            self.msg.text = "Selecione um usuário primeiro."
            return
        try:
            count = self.app.services.auth.revoke_all_sessions(self.selected_user)
            self.msg.text = f"{count} sessão(ões) revogada(s)."
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"

    def _create_role(self):
        try:
            perms = [p.strip() for p in self.role_perms_inp.text.split(",") if p.strip()]
            self.app.services.auth.create_role(self.role_name_inp.text.strip(), permissions=perms)
            self.role_name_inp.text = ""
            self.role_perms_inp.text = ""
            self.msg.text = "Perfil criado."
            self._reload()
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"


class ChangePasswordScreen(BoxLayout):
    """Troca obrigatória de senha: bloqueia o shell até o usuário definir nova senha."""

    def __init__(self, app, **kw):
        super().__init__(orientation="vertical", padding=dp(SPACE["xl"]), spacing=dp(SPACE["md"]), **kw)
        self.app = app
        top = wrap_label("Troca de senha obrigatória", bold=True, size=sp(TYPE["title"]), color=CURRENT["primary_text"])
        top.halign = "center"
        self.add_widget(top)
        self.scroll = BodyScroll()
        self.add_widget(self.scroll)
        card = Card()
        card.add_widget(
            SectionHeader(
                "Defina uma nova senha",
                "Por segurança, o acesso às demais funcionalidades fica bloqueado até a troca.",
            )
        )
        self.current_inp = text_input("Senha atual", password=True)
        self.new_inp = text_input("Nova senha (mín. 8 caracteres)", password=True)
        self.confirm_inp = text_input("Confirmar nova senha", password=True)
        self.confirm_inp.bind(on_text_validate=lambda *_: self._submit())
        card.add_widget(FieldRow("Senha atual:", self.current_inp, label_share=0.32))
        card.add_widget(FieldRow("Nova senha:", self.new_inp, label_share=0.32))
        card.add_widget(FieldRow("Confirmar:", self.confirm_inp, label_share=0.32))
        card.add_widget(ButtonRow(action_button("Alterar senha e continuar", lambda *_: self._submit(), primary=True)))
        self.msg = message_label()
        card.add_widget(self.msg)
        self.scroll.body.add_widget(card)

    def _submit(self):
        if self.new_inp.text != self.confirm_inp.text:
            self.msg.text = "Erro: a confirmação não coincide com a nova senha."
            return
        try:
            self.app.change_required_password(self.current_inp.text, self.new_inp.text)
        except Exception as exc:
            self.msg.text = f"Erro: {exc}"
