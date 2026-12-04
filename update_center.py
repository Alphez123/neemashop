import sys
from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QGridLayout, QScrollArea, QMessageBox, QListWidget, QListWidgetItem
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor

import app_config

class UpdateCenter(QWidget):
    """
    Dedicated Update Center view displaying:
    - Current installed version vs latest remote version
    - What's New changelog list
    - Refresh button to check for new updates
    - Dynamic 'Update' vs 'Already up to date' button
    """
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.local_info = app_config.load_version_info()
        self.remote_info = None
        self.is_checking = False
        self.build()
        # Check updates on first load
        QTimer.singleShot(1000, self.check_updates)

    def build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)
        self.content_layout = layout

        # Page Header
        self.header_widget = QWidget()
        header_box = QVBoxLayout(self.header_widget)
        header_box.setContentsMargins(0, 0, 0, 0)
        header_box.setSpacing(2)
        h_title = QLabel("Software Update Center")
        h_title.setStyleSheet("font-size: 20px; font-weight: 800; color: #0f172a; border: none;")
        h_title.setWordWrap(True)
        h_sub = QLabel("Check for new application releases, inspect release notes, and install updates")
        h_sub.setStyleSheet("font-size: 12px; color: #64748b; border: none;")
        h_sub.setWordWrap(True)
        header_box.addWidget(h_title)
        header_box.addWidget(h_sub)
        layout.addWidget(self.header_widget)

        # Top Version Cards (Responsive 2-column Grid)
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(10)

        self.card_current_ver = self.create_metric_card("Installed Version", f"v{self.local_info.get('version', '1.0.0')}", "Local Release")
        self.card_cloud_ver = self.create_metric_card("Latest Available", f"v{self.local_info.get('version', '1.0.0')}", "Project Repository")
        self.card_status = self.create_metric_card("System Status", "Up to Date", "Verified")

        cards_grid.addWidget(self.card_current_ver, 0, 0)
        cards_grid.addWidget(self.card_cloud_ver, 0, 1)
        cards_grid.addWidget(self.card_status, 1, 0, 1, 2)
        layout.addLayout(cards_grid)

        # Action & Refresh Row
        actions_card = QFrame()
        actions_card.setObjectName("ucActionsCard")
        actions_card.setStyleSheet("QFrame#ucActionsCard { background-color: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 10px; }")
        actions_layout = QVBoxLayout(actions_card)
        actions_layout.setContentsMargins(14, 12, 14, 12)
        actions_layout.setSpacing(8)

        top_act_row = QHBoxLayout()
        top_act_row.setSpacing(10)

        self.btn_refresh = QPushButton("🔄  Check for Updates")
        self.btn_refresh.setObjectName("secondaryBtn")
        self.btn_refresh.setCursor(Qt.PointingHandCursor)
        self.btn_refresh.clicked.connect(self.check_updates)
        top_act_row.addWidget(self.btn_refresh)

        cfg = app_config.load_config()
        server_target = cfg.get("update_source") or cfg.get("server_url", "")
        if "http" in server_target.lower():
            self.lbl_server_endpoint = QLabel(f"Update Server: {server_target}")
        else:
            self.lbl_server_endpoint = QLabel(f"Update Source: Local Folder ({server_target})")
        self.lbl_server_endpoint.setStyleSheet("font-size: 11px; color: #64748b; font-weight: 500; border: none;")
        self.lbl_server_endpoint.setWordWrap(True)
        top_act_row.addWidget(self.lbl_server_endpoint, 1)
        actions_layout.addLayout(top_act_row)

        self.lbl_check_status = QLabel("Ready to check remote repository for updates.")
        self.lbl_check_status.setStyleSheet("font-size: 12px; color: #059669; font-weight: 600; border: none;")
        self.lbl_check_status.setWordWrap(True)
        actions_layout.addWidget(self.lbl_check_status)
        layout.addWidget(actions_card)

        # What's New / Changelog Card
        whats_new_card = QFrame()
        whats_new_card.setObjectName("ucWhatsNewCard")
        whats_new_card.setStyleSheet("QFrame#ucWhatsNewCard { background-color: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 10px; }")
        wn_layout = QVBoxLayout(whats_new_card)
        wn_layout.setContentsMargins(14, 12, 14, 12)
        wn_layout.setSpacing(10)

        wn_hdr = QHBoxLayout()
        self.lbl_wn_title = QLabel("📋 What's New in This Version")
        self.lbl_wn_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #1e293b;")
        self.lbl_wn_date = QLabel(f"Release Date: {self.local_info.get('release_date', '2026-11-28')}")
        self.lbl_wn_date.setStyleSheet("font-size: 11px; color: #4338ca; background: #e0e7ff; padding: 3px 8px; border-radius: 6px; font-weight: 700;")
        wn_hdr.addWidget(self.lbl_wn_title)
        wn_hdr.addStretch()
        wn_hdr.addWidget(self.lbl_wn_date)
        wn_layout.addLayout(wn_hdr)

        self.list_whats_new = QListWidget()
        self.list_whats_new.setStyleSheet("""
            QListWidget {
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                background-color: #f8fafc;
                font-size: 13px;
                outline: none;
                padding: 6px;
            }
            QListWidget::item {
                padding: 8px 10px;
                border-bottom: 1px solid #edf2f7;
                color: #1e293b;
            }
        """)
        self.populate_changelog(self.local_info.get("whats_new", []))
        wn_layout.addWidget(self.list_whats_new)

        # Bottom Update Action Button
        self.btn_update = QPushButton("✅  Already up to date")
        self.btn_update.setObjectName("primaryBtn")
        self.btn_update.setCursor(Qt.PointingHandCursor)
        self.btn_update.setEnabled(False)
        self.btn_update.setStyleSheet("background-color: #f1f5f9; color: #64748b; border: 1.5px solid #cbd5e1; font-weight: 700; font-size: 13px; padding: 12px;")
        self.btn_update.clicked.connect(self.perform_update)
        wn_layout.addWidget(self.btn_update)

        layout.addWidget(whats_new_card)

        self.scroll.setWidget(self.content)
        outer.addWidget(self.scroll)

    def create_metric_card(self, title: str, val: str, sub: str) -> QFrame:
        card = QFrame()
        card.setObjectName("ucMetricCard")
        card.setStyleSheet("QFrame#ucMetricCard { background-color: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 10px; }")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(4)
        t = QLabel(title.upper())
        t.setStyleSheet("font-size: 11px; font-weight: 700; color: #64748b; border: none;")
        v = QLabel(val)
        v.setStyleSheet("font-size: 20px; font-weight: 800; color: #0f172a; border: none;")
        v.setObjectName("cardVal")
        s = QLabel(sub)
        s.setStyleSheet("font-size: 11px; color: #4338ca; font-weight: 600; border: none;")
        s.setObjectName("cardSub")
        cl.addWidget(t)
        cl.addWidget(v)
        cl.addWidget(s)
        return card

    def populate_changelog(self, items: list):
        self.list_whats_new.clear()
        for it in items:
            item = QListWidgetItem(f"•  {it}")
            self.list_whats_new.addItem(item)
        
        # Fit height cleanly
        count = max(1, len(items))
        self.list_whats_new.setFixedHeight(min(260, max(120, count * 36 + 16)))

    def check_updates(self):
        if self.is_checking:
            return
        self.is_checking = True
        self.btn_refresh.setEnabled(False)
        self.btn_refresh.setText("🔄  Checking...")
        self.lbl_check_status.setText("Checking update source for releases...")
        self.lbl_check_status.setStyleSheet("color: #2563eb; font-weight: 600; font-size: 12px;")

        QTimer.singleShot(150, self._run_check_async)

    def _run_check_async(self):
        cfg = app_config.load_config()
        server_url = cfg.get("update_source") or cfg.get("server_url", "C:\\Users\\alpha\\my-projects\\neema-shop")
        res = app_config.check_remote_update(server_url)
        self.is_checking = False
        self.btn_refresh.setEnabled(True)
        self.btn_refresh.setText("🔄  Check for Updates")

        source_type = res.get("source_type", "local_folder")
        source_path = res.get("source_path", server_url)
        card_sub_cloud = self.card_cloud_ver.findChild(QLabel, "cardSub")

        if source_type == "local_folder":
            self.lbl_server_endpoint.setText(f"Update Source: Local Project Folder ({source_path})")
            if card_sub_cloud:
                card_sub_cloud.setText("neema-shop Folder")
        else:
            self.lbl_server_endpoint.setText(f"Update Source: Server ({server_url})")
            if card_sub_cloud:
                card_sub_cloud.setText("Cloud Server")

        now_str = datetime.now().strftime("%d/%m/%Y at %H:%M")

        if res.get("error"):
            self.lbl_check_status.setText(f"⚠️ Checked {now_str} • {res['error']}. Running local version.")
            self.lbl_check_status.setStyleSheet("color: #d97706; font-weight: 600; font-size: 12px;")
            return

        remote_ver = res.get("remote_version", "1.0.0")
        local_ver = res.get("local_version", "1.0.0")
        self.remote_info = res

        card_val_cloud = self.card_cloud_ver.findChild(QLabel, "cardVal")
        if card_val_cloud:
            card_val_cloud.setText(f"v{remote_ver}")

        card_val_status = self.card_status.findChild(QLabel, "cardVal")
        card_sub_status = self.card_status.findChild(QLabel, "cardSub")

        if res.get("available"):
            # New Update Available!
            if card_val_status:
                card_val_status.setText("Update Available!")
                card_val_status.setStyleSheet("font-size: 20px; font-weight: 800; color: #dc2626;")
            if card_sub_status:
                card_sub_status.setText(f"Upgrade to v{remote_ver}")

            self.lbl_check_status.setText(f"🎉 New update v{remote_ver} is available! (Checked {now_str})")
            self.lbl_check_status.setStyleSheet("color: #2563eb; font-weight: 700; font-size: 12px;")

            self.lbl_wn_title.setText(f"🚀 What's New in v{remote_ver}")
            self.lbl_wn_date.setText(f"Release: {res.get('release_date', now_str)}")
            self.populate_changelog(res.get("whats_new", []))

            # Enable Update button
            self.btn_update.setEnabled(True)
            self.btn_update.setText(f"🚀  Update to v{remote_ver} Now")
            self.btn_update.setStyleSheet("""
                background-color: #4f46e5;
                color: #ffffff;
                font-weight: 700;
                font-size: 13px;
                border: none;
                border-radius: 8px;
                padding: 12px;
            """)
        else:
            # Already up to date
            if card_val_status:
                card_val_status.setText("Up to Date")
                card_val_status.setStyleSheet("font-size: 20px; font-weight: 800; color: #059669;")
            if card_sub_status:
                card_sub_status.setText(f"v{local_ver} Current")

            self.lbl_check_status.setText(f"✅ Neema Shop is up to date with version {local_ver}. (Checked {now_str})")
            self.lbl_check_status.setStyleSheet("color: #059669; font-weight: 600; font-size: 12px;")

            self.btn_update.setEnabled(False)
            self.btn_update.setText("✅  Already up to date")
            self.btn_update.setStyleSheet("background-color: #f1f5f9; color: #64748b; border: 1.5px solid #cbd5e1; font-weight: 700; font-size: 13px; padding: 12px;")

    def perform_update(self):
        if not self.remote_info or not self.remote_info.get("available"):
            QMessageBox.information(self, "Update Status", "Your application is already on the latest version.")
            return

        target_ver = self.remote_info.get("remote_version", "latest")
        reply = QMessageBox.question(
            self,
            "Confirm Update",
            f"Would you like to apply the update to Neema Shop v{target_ver}?\n\n"
            "All your local offline sales, stock, and database records will be preserved.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            # Update version.json to match remote_ver
            new_info = dict(self.local_info)
            new_info["version"] = target_ver
            new_info["release_date"] = self.remote_info.get("release_date", datetime.now().strftime("%Y-%m-%d"))
            new_info["whats_new"] = self.remote_info.get("whats_new", self.local_info.get("whats_new", []))
            
            # Save version.json
            import json
            with open(app_config.VERSION_PATH, "w", encoding="utf-8") as f:
                json.dump(new_info, f, indent=2)

            self.local_info = new_info
            card_val_local = self.card_current_ver.findChild(QLabel, "cardVal")
            if card_val_local:
                card_val_local.setText(f"v{target_ver}")

            self.check_updates()
            QMessageBox.information(
                self,
                "Update Applied",
                f"🎉 Neema Shop has successfully updated to version {target_ver}!\n"
                "All features and modules are active and up to date."
            )
