################################################################################
## Generated GUI Theme
################################################################################

init offset = -2

init python:
    gui.init(1280, 720)

define gui.accent_color = '#1a1f2c'
define gui.idle_color = '#9aa8bc'
define gui.idle_small_color = '#a6b2c4'
define gui.hover_color = '#4a5b7c'
define gui.selected_color = '#ffffff'
define gui.insensitive_color = '#9aa8bc78'
define gui.muted_color = '#080e15'
define gui.hover_muted_color = '#161a25'
define gui.text_color = '#b3c3dd'
define gui.interface_text_color = '#b3c3dd'

define gui.text_font = "DejaVuSans.ttf"
define gui.name_text_font = "DejaVuSans.ttf"
define gui.interface_text_font = "DejaVuSans.ttf"
define gui.title_text_font = "DejaVuSerif.ttf"
define gui.text_size = 28
define gui.name_text_size = 31
define gui.interface_text_size = 23
define gui.label_text_size = 30
define gui.notify_text_size = 18
define gui.title_text_size = 56

define gui.main_menu_background = "assets/ui/title_background.png"
define gui.game_menu_background = "assets/ui/menu_background.png"
define gui.main_menu_text_color = '#b3c3dd'

define gui.textbox_height = 226
define gui.textbox_yalign = 1.0
define gui.name_xpos = 98
define gui.name_ypos = 18
define gui.name_xalign = 0.0
define gui.namebox_width = None
define gui.namebox_height = None
define gui.namebox_borders = Borders(18, 14, 18, 14)
define gui.namebox_tile = False
define gui.dialogue_xpos = 84
define gui.dialogue_ypos = 74
define gui.dialogue_width = 1112
define gui.dialogue_text_xalign = 0.0

define gui.button_width = None
define gui.button_height = 54
define gui.button_borders = Borders(18, 14, 18, 14)
define gui.button_tile = False
define gui.button_text_font = gui.interface_text_font
define gui.button_text_size = gui.interface_text_size
define gui.button_text_idle_color = '#b3c3dd'
define gui.button_text_hover_color = '#ffffff'
define gui.button_text_selected_color = '#ffffff'
define gui.button_text_insensitive_color = '#9aa8bc78'
define gui.button_text_xalign = 0.5
define gui.page_button_borders = Borders(16, 12, 16, 12)
define gui.quick_button_borders = Borders(12, 8, 12, 8)
define gui.quick_button_text_size = 16
define gui.quick_button_text_idle_color = '#9aa8bc'
define gui.quick_button_text_selected_color = '#1a1f2c'

define gui.choice_button_width = 860
define gui.choice_button_height = None
define gui.choice_button_tile = False
define gui.choice_button_borders = Borders(28, 18, 28, 18)
define gui.choice_button_text_font = gui.text_font
define gui.choice_button_text_size = 26
define gui.choice_button_text_xalign = 0.5
define gui.choice_button_text_idle_color = '#b3c3dd'
define gui.choice_button_text_hover_color = '#ffffff'

define gui.slot_button_width = 276
define gui.slot_button_height = 206
define gui.slot_button_borders = Borders(18, 18, 18, 18)
define gui.slot_button_text_size = 14
define gui.slot_button_text_xalign = 0.5
define gui.slot_button_text_idle_color = '#9aa8bc'
define config.thumbnail_width = 256
define config.thumbnail_height = 144
define gui.file_slot_cols = 3
define gui.file_slot_rows = 2

define gui.navigation_xpos = 54
define gui.skip_ypos = 12
define gui.notify_ypos = 42
define gui.choice_spacing = 18
define gui.navigation_spacing = 10
define gui.pref_spacing = 12
define gui.pref_button_spacing = 8
define gui.page_spacing = 8
define gui.slot_spacing = 14
define gui.main_menu_text_xalign = 0.0

define gui.frame_borders = Borders(18, 18, 18, 18)
define gui.confirm_frame_borders = Borders(28, 28, 28, 28)
define gui.skip_frame_borders = Borders(14, 10, 22, 10)
define gui.notify_frame_borders = Borders(14, 10, 18, 10)
define gui.frame_tile = False

define gui.bar_size = 18
define gui.scrollbar_size = 14
define gui.slider_size = 20
define gui.bar_tile = False
define gui.scrollbar_tile = False
define gui.slider_tile = False
define gui.bar_borders = Borders(8, 8, 8, 8)
define gui.scrollbar_borders = Borders(6, 6, 6, 6)
define gui.slider_borders = Borders(8, 8, 8, 8)
define gui.vbar_borders = Borders(8, 8, 8, 8)
define gui.vscrollbar_borders = Borders(6, 6, 6, 6)
define gui.vslider_borders = Borders(8, 8, 8, 8)
define gui.unscrollable = "hide"

define config.history_length = 400
define gui.history_height = None
define gui.history_name_xpos = 64
define gui.history_name_ypos = 0
define gui.history_name_width = 180
define gui.history_name_xalign = 0.0
define gui.history_text_xpos = 250
define gui.history_text_ypos = 4
define gui.history_text_width = 770
define gui.history_text_xalign = 0.0

define gui.nvl_borders = Borders(18, 18, 18, 24)
define gui.nvl_height = 160
define gui.nvl_spacing = 12
define gui.nvl_name_xpos = 150
define gui.nvl_name_ypos = 0
define gui.nvl_name_width = 170
define gui.nvl_name_xalign = 1.0
define gui.nvl_text_xpos = 340
define gui.nvl_text_ypos = 8
define gui.nvl_text_width = 820
define gui.nvl_text_xalign = 0.0
define gui.nvl_thought_xpos = 140
define gui.nvl_thought_ypos = 8
define gui.nvl_thought_width = 940
define gui.nvl_thought_xalign = 0.0
define gui.nvl_button_xpos = 340
define gui.nvl_button_xalign = 0.0

define gui.language = "unicode"

define gui.panel_fill_color = '#0a121be1'
define gui.panel_soft_color = '#151f2cd2'
define gui.panel_strong_color = '#070c13ec'
define gui.namebox_fill_color = '#0f141deb'
define gui.dialogue_panel_color = '#0a121be1'
define gui.choice_idle_background = '#0c141ee4'
define gui.choice_hover_background = '#303541f4'
define gui.stroke_color = '#434751'
define gui.text_shadow_color = '#05070bd2'
define gui.menu_overlay_color = '#050a108a'
define gui.game_overlay_color = '#071018a8'
define gui.scroll_track_color = '#060b11cc'
define gui.scroll_thumb_color = '#1a1f2ce8'

init python:
    @gui.variant
    def small():
        gui.text_size = 31
        gui.name_text_size = 34
        gui.interface_text_size = 28
        gui.button_text_size = 28
        gui.choice_button_width = 1180
        gui.textbox_height = 250
        gui.dialogue_xpos = 58
        gui.dialogue_width = 1160
        gui.file_slot_cols = 2
        gui.file_slot_rows = 2
        gui.navigation_xpos = 28
