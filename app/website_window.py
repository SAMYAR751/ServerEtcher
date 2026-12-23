
import flet as ft

from pathlib import Path
from app.website_studio import (
    create_website,
    get_releases,
    install_release,
    load_config,
    save_config
)


def WebsiteWindow(page: ft.Page):

    page.title = "ServerEtcher | Website Studio"
    page.window.width = 920
    page.window.height = 650
    page.window.min_width = 760
    page.window.min_height = 540

    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#080D18"
    page.padding = 20

    config = load_config()

    destination = ft.TextField(
        label="Website Directory",
        hint_text="C:/Websites/MyWebsite",
        expand=True
    )

    project_name = ft.TextField(
        label="Project Name",
        value="MyWebsite"
    )

    template = ft.Dropdown(
        label="Template",
        value="html",
        options=[
            ft.dropdown.Option("html", "HTML / CSS / JS"),
            ft.dropdown.Option("php", "PHP Website"),
        ]
    )

    repo = ft.TextField(
        label="GitHub Repository",
        value=config.get("github_repo", ""),
        hint_text="owner/repository"
    )

    status = ft.Text(
        "Ready",
        color="#9CAAC0"
    )

    progress = ft.ProgressBar(
        value=0,
        color="#56E0CE",
        bgcolor="#1C2940"
    )

    releases = ft.Dropdown(
        label="Available Releases",
        options=[]
    )

    release_cache = {}

    def show_message(message):

        status.value = message
        page.update()

    def create_project(e):

        try:

            result = create_website(
                destination.value,
                project_name.value,
                template.value
            )

            show_message(
                f"Website created: {result['files']} files"
            )

        except Exception as ex:

            show_message(str(ex))

    def save_repository(e):

        try:

            save_config(
                github_repo=repo.value
            )

            show_message(
                "GitHub repository saved"
            )

        except Exception as ex:

            show_message(str(ex))

    def check_releases(e):

        try:

            save_config(
                github_repo=repo.value
            )

            show_message(
                "Checking GitHub Releases..."
            )

            items = get_releases(repo.value)

            release_cache.clear()

            releases.options = []

            for item in items:

                label = (
                    f"{item['tag']} | "
                    f"{item['name']}"
                )

                release_cache[item["tag"]] = item

                releases.options.append(
                    ft.dropdown.Option(
                        item["tag"],
                        label
                    )
                )

            if items:
                releases.value = items[0]["tag"]

            show_message(
                f"{len(items)} releases found"
            )

            page.update()

        except Exception as ex:

            show_message(
                f"GitHub Error: {ex}"
            )

    def install_selected(e):

        selected = releases.value

        if not selected:
            show_message("Select a release first")
            return

        release = release_cache.get(selected)

        if not release:
            show_message("Release not found")
            return

        def update_progress(value, message):

            progress.value = value / 100
            status.value = message
            page.update()

        def confirm_install(event):

            dialog.open = False
            page.update()

            try:

                result = install_release(
                    repo.value,
                    release,
                    destination.value,
                    update_progress
                )

                show_message(
                    f"Updated {result['updated']} files. "
                    f"Backup: {result['backup']}"
                )

            except Exception as ex:

                show_message(
                    f"Update failed: {ex}"
                )

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Install GitHub Release?"),
            content=ft.Text(
                "Files may be replaced. "
                "Existing environment and secret files "
                "are excluded. A backup will be created."
            ),
            actions=[
                ft.TextButton(
                    "Cancel",
                    on_click=lambda e: (
                        setattr(dialog, "open", False),
                        page.update()
                    )
                ),
                ft.FilledButton(
                    "Install",
                    on_click=confirm_install
                )
            ]
        )

        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    header = ft.Row(
        controls=[
            ft.Icon(
                ft.Icons.LANGUAGE_ROUNDED,
                color="#56E0CE",
                size=32
            ),
            ft.Column(
                controls=[
                    ft.Text(
                        "Website Studio",
                        size=24,
                        weight=ft.FontWeight.BOLD
                    ),
                    ft.Text(
                        "Create, manage and update websites",
                        color="#9CAAC0",
                        size=12
                    )
                ],
                spacing=2
            )
        ]
    )

    create_card = ft.Container(
        bgcolor="#111B2D",
        border_radius=18,
        padding=20,
        content=ft.Column(
            controls=[
                ft.Text(
                    "Create Website",
                    size=18,
                    weight=ft.FontWeight.BOLD
                ),
                project_name,
                destination,
                template,
                ft.FilledButton(
                    "Create Project",
                    icon=ft.Icons.ADD_ROUNDED,
                    on_click=create_project
                )
            ]
        )
    )

    github_card = ft.Container(
        bgcolor="#111B2D",
        border_radius=18,
        padding=20,
        content=ft.Column(
            controls=[
                ft.Text(
                    "GitHub Release Manager",
                    size=18,
                    weight=ft.FontWeight.BOLD
                ),
                repo,
                ft.Row(
                    controls=[
                        ft.OutlinedButton(
                            "Save Repository",
                            icon=ft.Icons.SAVE,
                            on_click=save_repository
                        ),
                        ft.OutlinedButton(
                            "Check Releases",
                            icon=ft.Icons.REFRESH,
                            on_click=check_releases
                        )
                    ],
                    wrap=True
                ),
                releases,
                ft.FilledButton(
                    "Install Selected Release",
                    icon=ft.Icons.SYSTEM_UPDATE_ALT,
                    on_click=install_selected
                )
            ]
        )
    )

    page.add(
        ft.Column(
            controls=[
                header,
                ft.Divider(color="#26334B"),
                ft.Row(
                    controls=[
                        ft.Container(
                            content=create_card,
                            expand=True
                        ),
                        ft.Container(
                            content=github_card,
                            expand=True
                        )
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.START
                ),
                progress,
                status
            ],
            expand=True,
            scroll=ft.ScrollMode.AUTO
        )
    )


def open_website_window():

    ft.app(
        target=WebsiteWindow
    )
