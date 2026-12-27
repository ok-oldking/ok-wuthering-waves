"""Bind target selectors to one task without changing the framework's form class."""
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QVBoxLayout

from ok.ui.qt.tasks.config_editors import ConfigEditor


def install_editor(task, key, title, factory, fields, *, global_only=False, edit=None):
    spec = dict(task.config_type.get(key, {}))
    if global_only:
        spec.update(type='button', global_only=True)
    if hasattr(ConfigEditor, 'on_form_ready'):
        spec['editor_factory'] = factory
    else:
        # Older ok-script supports action rows. Edit a draft so Cancel is lossless.
        def open_editor(config):
            if edit:
                edit(config)
                return
            draft = dict(config)
            dialog = QDialog(QApplication.activeWindow())
            dialog.setWindowTitle(title)
            try:
                layout = QVBoxLayout(dialog)
                form = SimpleNamespace(config=draft, config_description=task.config_description)
                editor = factory(form, key, draft.get(key))
                layout.addWidget(editor)
                buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
                buttons.accepted.connect(dialog.accept)
                buttons.rejected.connect(dialog.reject)
                layout.addWidget(buttons)
                if dialog.exec():
                    for field in fields:
                        if field in draft:
                            config[field] = draft[field]
            finally:
                dialog.deleteLater()

        config = task.config
        spec.update(type='button', text=title, callback=lambda: open_editor(config),
                    account_action=open_editor)
    task.config_type[key] = spec


def account_types(types, config):
    """Keep shared actions out of account forms and bind old buttons to the draft."""
    if not any(isinstance(spec, dict) and (spec.get('global_only') or spec.get('account_action'))
               for spec in (types or {}).values()):
        return types
    result = {}
    for key, spec in (types or {}).items():
        if isinstance(spec, dict):
            if spec.get('global_only'):
                continue
            if action := spec.get('account_action'):
                spec = dict(spec, callback=lambda checked=False, fn=action: fn(config))
        result[key] = spec
    return result
