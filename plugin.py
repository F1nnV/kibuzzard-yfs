import os
import sys
import time
import tempfile
import logging
import logging.handlers
import wx
import wx.aui
from wx import FileConfig

import pcbnew
import base64
import json
from .dialog import Dialog

from .buzzard.buzzard import Buzzard

LOGGER_NAME = 'kibuzzard'


def flip_footprint(fp, pos):
    # KiCad 9+ takes a flip direction; older versions a left/right bool
    try:
        fp.Flip(pos, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    except (AttributeError, TypeError):
        fp.Flip(pos, True)


class KiBuzzardPlugin(pcbnew.ActionPlugin, object):

    def __init__(self):
        super(KiBuzzardPlugin, self).__init__()

        # Store user config alongside personal presets so PCM plugin updates
        # don't wipe saved settings.
        self.config_file = os.path.join(
            os.path.expanduser('~'), 'Documents', 'KiCad', 'KiBuzzard', 'config.json'
        )
        self.InitLogger()
        self.logger = logging.getLogger(LOGGER_NAME)

        self.name = "Create Labels"
        self.category = "Modify PCB"
        self.pcbnew_icon_support = hasattr(self, "show_toolbar_button")
        self.show_toolbar_button = True
        icon_dir = os.path.dirname(__file__)
        self.icon_file_name = os.path.join(icon_dir, 'icon.png')
        self.description = "Create Labels"
        
        self._pcbnew_frame = None

        self.kicad_build_version = pcbnew.GetBuildVersion()

    def IsVersion(self, VersionStr):
        for v in VersionStr:
            if v in self.kicad_build_version:
                return True
        return False

    def Run(self):
        if self._pcbnew_frame is None:
            try:
                tlws = wx.GetTopLevelWindows()
                for i in range(len(tlws)):
                    title = tlws[i].GetTitle()
                    if wx.GetTranslation('pcbnew') in title and not 'python' in title.lower():
                        self._pcbnew_frame = tlws[i]
                    elif wx.GetTranslation('PCB Editor') in title:
                        self._pcbnew_frame = tlws[i]
            except Exception:
                self.logger.log(logging.ERROR, "Couldn't find PCB editor window. Automatic interactive placement of labels won't work.")

        def run_buzzard(dlg, p_buzzard): 
            self.logger.log(logging.DEBUG, "Running KiBuzzard")

            if len(dlg.polys) == 0:
                self.logger.log(logging.DEBUG, "No polygons to render")
                dlg.EndModal(wx.ID_OK)
                return

            if self.IsVersion(['5.99','6.', '7.', '8.', '9.', '10.']):
                json_str = json.dumps(dlg.label_params, sort_keys=True)
                encoded_str = base64.b64encode(json_str.encode('utf-8')).decode('ascii')
                footprint_string = p_buzzard.create_v6_footprint(parm_text=encoded_str)

                if dlg.updateFootprint is None:
                    # New footprint
                    self.logger.log(logging.DEBUG, "Loading label onto clipboard")
                    clipboard = wx.Clipboard.Get()
                    if clipboard.Open():
                        clipboard.SetData(wx.TextDataObject(footprint_string))
                        clipboard.Close()
                    else:                    
                        self.logger.log(logging.DEBUG, "Clipboard error")
    
                else:
                    # Create new footprint, and replace old ones place
                    self.logger.log(logging.DEBUG, "Updating selected footprint {}".format(dlg.updateFootprint))
                    try:
                        b = pcbnew.GetBoard()
                        
                        pos = dlg.updateFootprint.GetPosition()
                        orient = dlg.updateFootprint.GetOrientationDegrees()
                        wasOnBackLayer = dlg.updateFootprint.GetLayer() == pcbnew.B_Cu

                        self.logger.log(logging.DEBUG, " pos: {}".format(pos))
                        self.logger.log(logging.DEBUG, " orient: {}".format(orient))
                        self.logger.log(logging.DEBUG, " need_flip: {}".format(wasOnBackLayer))
                        
                        try:
                            io = pcbnew.PCB_PLUGIN()
                        except AttributeError:
                            io = pcbnew.PCB_IO_KICAD_SEXPR()
                        
                        new_fp = pcbnew.Cast_to_FOOTPRINT(io.Parse(footprint_string))
                        b.Add(new_fp)
                        new_fp.SetPosition(pos)
                        # Flip before setting orientation (unless the new label
                        # was already generated on a back layer)
                        if wasOnBackLayer and new_fp.GetLayer() != pcbnew.B_Cu:
                            flip_footprint(new_fp, pos)
                        new_fp.SetOrientationDegrees(orient)

                        b.Remove(dlg.updateFootprint)
                    except Exception:
                        import traceback
                        wx.LogError(traceback.format_exc())
            else:
                self.logger.log(logging.ERROR, "Version check failed \"{}\" not in version list".format(self.kicad_build_version))
            dlg.EndModal(wx.ID_OK)

        dlg = Dialog(self._pcbnew_frame, self.config_file, Buzzard(), run_buzzard)
    
        try:
            if dlg.ShowModal() == wx.ID_OK:
                if len(dlg.polys) == 0:
                    return 
                # Don't try to paste if we've updated a footprint
                if dlg.updateFootprint is not None:
                    return
                
                if self.IsVersion(['5.99','6.', '7.', '8.', '9.', '10.']):
                    if self._pcbnew_frame is not None:
                        # Set focus to main window and attempt to execute a Paste operation 
                        try:
                            evt = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
                            evt.SetKeyCode(ord('V'))
                            #evt.SetUnicodeKey(ord('V'))
                            evt.SetControlDown(True)
                            self.logger.log(logging.INFO, "Using wx.KeyEvent for paste")
                    
                            wnd = [i for i in self._pcbnew_frame.Children if i.ClassName == 'wxWindow'][0]

                            self.logger.log(logging.INFO, " Injecting event: {} into window: {}".format(evt, wnd))
                            wx.PostEvent(wnd, evt)
                        except Exception:
                            # Likely on Linux with old wx python support :(
                            self.logger.log(logging.INFO, "Using wx.UIActionSimulator for paste")
                            keyinput = wx.UIActionSimulator()
                            self._pcbnew_frame.Raise()
                            self._pcbnew_frame.SetFocus()
                            wx.MilliSleep(100)
                            wx.Yield()
                            # Press and release CTRL + V
                            keyinput.Char(ord("V"), wx.MOD_CONTROL)
                            wx.MilliSleep(100)
                    else:
                        self.logger.log(logging.ERROR, "No pcbnew window found")
                else:
                    self.logger.log(logging.ERROR, "Version check failed \"{}\" not in version list".format(self.kicad_build_version))
        finally:
            # A pending preview timer firing on a destroyed dialog crashes KiCad
            dlg.timer.Stop()
            dlg.Destroy()
                        
                    
    def InitLogger(self):
        """Log to <Documents>/KiCad/KiBuzzard/kibuzzard.log.

        Only KiBuzzard's own logger is configured. The root logger and stderr
        are left alone: KiCad shares one Python interpreter between all
        plugins, and its stderr can be a wx console that crashes when written
        to from another thread. The log file is kept out of the plugin folder
        so the Plugin and Content Manager can update or remove the plugin
        (an open file there blocks it on Windows), and handlers are only added
        once, because KiCad re-imports plugins on every refresh.
        """
        logger = logging.getLogger(LOGGER_NAME)
        logger.propagate = False
        if getattr(logger, '_kibuzzard_configured', False):
            return
        logger.setLevel(logging.DEBUG)
        logger._kibuzzard_configured = True

        handler = None
        for log_dir in (os.path.dirname(self.config_file), tempfile.gettempdir()):
            try:
                os.makedirs(log_dir, exist_ok=True)
                handler = logging.handlers.RotatingFileHandler(
                    os.path.join(log_dir, 'kibuzzard.log'),
                    maxBytes=512 * 1024, backupCount=1, encoding='utf-8', delay=True)
                break
            except Exception:
                continue
        if handler is None:
            logger.addHandler(logging.NullHandler())
            return
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(name)s %(lineno)d:%(message)s", datefmt="%m-%d %H:%M:%S"))
        logger.addHandler(handler)
