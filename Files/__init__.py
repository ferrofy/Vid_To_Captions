from Files.App_Config import Default_Settings
from Files.Settings_Manager import Load_Settings, Reset_Settings, Save_Settings
from Files.Video_Processor import Process_Video


def Run_Gui():
    from Files.Gui_App import Caption_App

    App = Caption_App()
    App.Run()


__all__ = [
    "Default_Settings",
    "Load_Settings",
    "Save_Settings",
    "Reset_Settings",
    "Process_Video",
    "Run_Gui",
]
