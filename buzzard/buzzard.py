# Original code from: https://github.com/sparkfunX/Buzzard
import os
import time
import copy
import re
import wx

from fontTools.ttLib import ttFont
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.basePen import decomposeQuadraticSegment

from svg2mod import svg, svg2mod
from svg2mod.exporter import Svg2ModExport, Svg2ModExportLatest, DEFAULT_DPI
from svg2mod.importer import Svg2ModImport

class Padding():
    def __init__(self):
        self.left = 0.001
        self.right = 0.001
        self.top = 0.001
        self.bottom = 0.001        


class Buzzard():
    def __init__(self):
        self.fontName = 'FredokaOne'
        self.layer = 'F.Cu'
        self.verbose = True
        self.scaleFactor = 96/4
        self.subSampling = 0.1
        self.traceWidth = 0.1
        self.padding = Padding()
        self.width = 0
        self.minHeight = 0.1
        self.alignment = ''
        self.leftCap = ''                # Used to store cap shape for left side of tag
        self.rightCap = ''               # Used to store cap shape for right side of tag-
        self.svgText = None
        self.inlineFormat = False
        self.lineOverThickness = 2
        self.lineOverStyle = 'Square'
        self.lineSpacing = 15
        #self.SystemFonts = svg.Text._system_fonts

        #svg.Text.load_system_fonts()

        fnt_lib = svg.Text._system_fonts
        if fnt_lib is None:
            fnt_lib = {}

        # Load the bundled fonts, plus Century Gothic from this computer
        from . import fonts
        for name, path in fonts.all_fonts().items():
            fnt_lib[name] = {'Path': path}

    def generate(self, inString):
        from . import fonts
        self.fontName = fonts.resolve(self.fontName)   # missing font -> fallback
        self.precision = 1.0
        self.center_on_bbox = True
        self.svgText = self.renderLabel(inString)
        self.svgText.style['fill'] = True
        
        mod = Svg2Points(Svg2ModImport(), precision=1.0, scale_factor=1.0, center=True)
        mod.add_svg_element(self.svgText)
        mod.write()

        return mod.polys

    def generate_connector(self, params):
        '''Build a connector box label. Returns the ConnectorBox Result;
        preview polygons (box units, centred) are in result.polys.'''
        from .connector_box import ConnectorBox
        from . import fonts
        if not hasattr(self, '_connector_box'):
            self._connector_box = ConnectorBox()
        params = dict(params)
        params['font'] = fonts.resolve(params.get('font') or fonts.DEFAULT_FONT)
        result = self._connector_box.build(params)
        result.polys = []
        if result.svg is None:
            return result
        self.svgText = result.svg
        from .connector_box import normalise
        self.layer = normalise(params)['layer']
        self.scaleFactor = result.scale_factor
        # The box is already centred on (0, 0) so the footprint anchor is the
        # exact centre of the box, even if some text overflows it. Overlay
        # rects are in box coordinates, offset by the centre.
        from .connector_box import UNITS_PER_MM
        self.center_on_bbox = False
        result.center = (result.width * UNITS_PER_MM / 2.0, result.length * UNITS_PER_MM / 2.0)

        # Finer curves than labels (box units are 0.1 mm): smooth on the board
        # and in the preview
        self.precision = 0.25
        mod = Svg2Points(Svg2ModImport(), precision=self.precision, scale_factor=1.0, center=False)
        mod.add_svg_element(self.svgText)
        mod.write()
        result.polys = mod.polys
        return result

    def text_height(self, char_used_for_height='H'):
        # t is an svg Text element
        from . import fonts
        t = svg.Text()

        t.set_font(fonts.resolve(self.fontName))
        t.add_text(char_used_for_height)
        
        # This needs to be called to convert raw text to useable path elements
        t.convert_to_path()

        bbox = t.bbox()
        return bbox[1].y - bbox[0].y

    # ******************************************************************************
    #
    # Create SVG Document containing properly formatted inString
    #
    #
    def renderLabel(self, inString):
        # t is an svg Text element
        t = svg.Text()

        t.set_font(self.fontName)

        if self.inlineFormat == True:
            t = self.formatString(inString, self.fontName)
        else:
            lines = inString.split('\n')
            # Previously every line started at x=0, so multi-line labels
            # were always left aligned regardless of the Alignment setting.
            # Measure each line on its own and shift its origin so the
            # lines line up according to the requested alignment.
            for i,s in enumerate(lines):
                x = self._lineAlignShift(self._measureLine(s))
                t.add_text(s, origin=svg.Point(x, self.lineSpacing * i), inherit=False)

            # This needs to be called to convert raw text to useable path elements
            t.convert_to_path()

        # bounds check padding
        padding = self.padding

        bbox = t.bbox()
        height = bbox[1].y - bbox[0].y
        
        height += padding.top + padding.bottom
        width = bbox[1].x - bbox[0].x
        textWidth = (width + (self.padding.left + self.padding.right))


        fixedWidth = max(0, self.width - (self.padding.left + self.padding.right))
        width = max(width, fixedWidth)

        alignmentOffset = 0
        if self.alignment == 'Left' or fixedWidth != width:
            alignmentOffset = 0
        elif self.alignment == 'Center':
            alignmentOffset = (self.width - textWidth)/2
        elif self.alignment == 'Right':
            alignmentOffset = (self.width - textWidth)
            
        # Create outline around text 
        if (self.leftCap != '') and (self.rightCap != ''):
            pstr = "M {},{} ".format(bbox[0].x - alignmentOffset, bbox[0].y-padding.top)
            pstr += "h {} ".format(-padding.left)
            
            if self.leftCap == 'round':
                pstr += "a {},{} 0 0 0 0,{} ".format(height/2,height/2,height)
            if self.leftCap == 'square':
                pstr += "v {} ".format(height)
            if self.leftCap == 'fslash':
                pstr += "l {},{} h {} ".format(-0.3*height, height, 0.3*height)
            if self.leftCap == 'bslash':
                pstr += "h {} l {},{} ".format(-0.3*height, 0.3*height, height)
            if self.leftCap == 'pointer':
                pstr += "l {},{} l {},{} ".format(height/-3, height/2, height/3, height/2)
            if self.leftCap == 'flagtail':
                pstr += "h {} l {},{} l {},{} h {}".format(height/-3, height/3, height/2, height/-3, height/2, height/3)

            pstr += "h {} ".format(padding.left)        
            pstr += "h {} ".format(width)
            pstr += "h {} ".format(padding.right)
            
            if self.rightCap == 'round':
                pstr += "a {},{} 0 0 0 0,{} ".format(height/2, height/2,-height)
            if self.rightCap == 'square':
                pstr += "v {} ".format(-height)
            if self.rightCap == 'fslash':
                pstr += "l {},{} h {} ".format(0.3*height, -height, -0.3*height)
            if self.rightCap == 'bslash':
                pstr += "h {} l {},{} ".format(0.3*height, -0.3*height, -height)
            if self.rightCap == 'pointer':
                pstr += "l {},{} l {},{} ".format(height/3, height/-2, height/-3, height/-2)
            if self.rightCap == 'flagtail':
                pstr += "h {} l {},{} l {},{} h {}".format(height/3, height/-3, height/-2, height/3, height/-2, height/-3)
            
            pstr += "h {} ".format(-padding.right)
            pstr += "h {} z".format(-width)

            p = svg.Path()
            p.parse(pstr)
            t.paths.append([p])

        return t

    def _measureLine(self, s):
        '''Return (x_min, x_max) of the ink of a single line rendered at x=0,
        or None if the line has no visible glyphs.'''
        if len(s.strip()) == 0:
            return None
        m = svg.Text()
        m.set_font(self.fontName)
        m.add_text(s)
        m.convert_to_path()
        if not m.paths or not any(len(p) for p in m.paths):
            return None
        bbox = m.bbox()
        return (bbox[0].x, bbox[1].x)

    def _lineAlignShift(self, extent):
        '''Origin x for a line so that, across all lines, the ink is aligned
        to x=0 (Left), centred on x=0 (Center) or ends at x=0 (Right).'''
        if extent is None:
            return 0
        x_min, x_max = extent
        if self.alignment == 'Center':
            return -(x_min + x_max) / 2
        if self.alignment == 'Right':
            return -x_max
        return -x_min

    def create_v6_footprint(self, parm_text=None):
        name = "kibuzzard-{:8X}".format(int(round(time.time())))
        # Back-side layers: build the front-side footprint, then mirror it
        # (that is exactly how KiCad stores a footprint flipped to the back).
        layer = self.layer
        back = layer.startswith("B.")
        if back:
            layer = "/".join("F." + l[2:] if l.startswith("B.") else l for l in layer.split("/"))
        mod = Svg2ModExportLatestCustom(Svg2ModImport(module_name=name, module_value="G***"), precision=getattr(self, 'precision', 1.0), scale_factor=self.scaleFactor, center=getattr(self, 'center_on_bbox', True), params=parm_text)
        if layer == "F.Cu/F.Mask":
            mod.add_svg_element(self.svgText, layer="F.Cu")
            offset_text = copy.copy(self.svgText)
            offset_text.style["stroke-width"] = 0.2
            mod.add_svg_element(offset_text, layer="F.Mask")
        else:
            mod.add_svg_element(self.svgText, layer=layer)
        mod.write()
        data = mod.raw_file_data
        return mirror_to_back(data) if back else data
    
    # ******************************************************************************
    #
    #   Inline formatting brought over from Buzzard Classic
    #   - Supports lineover denoted by ~{} 
    #   - Lineover has selectable thickness and style
    #   - Supports tag cap shapes denoted by ()[]<>/\
    #   
    def formatString(self, inString, fontName):

        formattedText = None
        # Get the width of a space for this typeface
        spaceWidth = self.getSpaceWidth(fontName)

        # In case lineover thickness gets set to 0
        if self.lineOverThickness == 0:
            self.lineOverThickness = 1

        # Detect endcap characters and remove them
        inString = self.extractEndcaps(inString)

        for lineIndex,lineString in enumerate(inString.split('\n')):
            # First pass at x=0 to measure the line, second pass shifted so
            # the line honours the Alignment setting (like plain text does).
            elements = self._formatLine(lineString, lineIndex, fontName, spaceWidth, 0)
            extent = self._elementsExtent(elements)
            shift = self._lineAlignShift(extent)
            if shift != 0:
                elements = self._formatLine(lineString, lineIndex, fontName, spaceWidth, shift)

            for e in elements:
                if formattedText is None:
                    # The first rendered chunk becomes the container
                    formattedText = e
                else:
                    formattedText.paths.append([e])

        if formattedText is None:
            formattedText = svg.Text()
            formattedText.set_font(fontName)

        return(formattedText)

    def _elementsExtent(self, elements):
        xs = []
        for e in elements:
            if isinstance(e, svg.Text):
                if not e.paths or not any(len(p) for p in e.paths):
                    continue
            b = e.bbox()
            xs += [b[0].x, b[1].x]
        if not xs:
            return None
        return (min(xs), max(xs))

    def _formatLine(self, lineString, lineIndex, fontName, spaceWidth, startX):
        '''Render one line of inline-formatted text starting at startX.
        Returns a list of svg elements (Text chunks and overline Paths).'''
        elements = []
        horizontalOffset = startX
        lineY = self.lineSpacing * lineIndex

        for chunk in re.split(r"(~{.*?})", lineString):

            # Weed out empty matches from the split
            if len(chunk) == 0 or chunk.isspace():
                continue

            chunkPath = svg.Text()
            chunkPath.set_font(fontName)

            # If this chunk is marked up for overlining...
            if chunk.startswith("~{") and chunk.endswith("}"):
                chunk = chunk[2:-1]
                preSpaces = 0
                # Count up leading spaces, remove them from the string, and add to the offset
                while chunk.startswith(" "):
                    chunk = chunk[1:]
                    horizontalOffset += spaceWidth
                    preSpaces += 1
                postSpaces = 0
                # Count up trailing spaces, remove them from the string
                while chunk.endswith(" "):
                    chunk = chunk[:-1]
                    postSpaces += 1
                if len(chunk) == 0:
                    horizontalOffset += postSpaces * spaceWidth
                    continue
                # Render the text
                chunkPath.add_text(chunk, origin=svg.Point(horizontalOffset, lineY))
                chunkPath.convert_to_path()
                bbox = chunkPath.bbox()
                elements.append(chunkPath)

                # Render the overline
                x0 = bbox[0].x - (preSpaces*spaceWidth)
                x1 = bbox[1].x + (postSpaces*spaceWidth)
                if self.lineOverStyle == "Rounded":
                    pstr = "M {},{} ".format(x0, bbox[0].y-1)
                    pstr += "a {},{} 0 0 1 0,{} ".format(self.lineOverThickness/2, self.lineOverThickness/2,-self.lineOverThickness)
                    pstr += "L {},{} ".format(x1, bbox[0].y-(self.lineOverThickness+1))
                    pstr += "a {},{} 0 0 1 0,{} ".format(self.lineOverThickness/2, self.lineOverThickness/2,self.lineOverThickness)
                    pstr += "z"
                else:
                    pstr = "M {},{} ".format(x0, bbox[0].y-1)
                    pstr += "L {},{} ".format(x0, bbox[0].y-(self.lineOverThickness+1))
                    pstr += "L {},{} ".format(x1, bbox[0].y-(self.lineOverThickness+1))
                    pstr += "L {},{} ".format(x1, bbox[0].y-1)
                    pstr += "z"

                p = svg.Path()
                p.parse(pstr)
                elements.append(p)
                horizontalOffset += (bbox[1].x - bbox[0].x) + postSpaces * spaceWidth

            # If this chunk is not marked up for overlining...
            else:
                # Count up leading spaces, remove them from the string, and add to the offset
                while chunk.startswith(" "):
                    chunk = chunk[1:]
                    horizontalOffset += spaceWidth
                postSpaces = 0
                while chunk.endswith(" "):
                    chunk = chunk[:-1]
                    postSpaces += 1
                # Render the text
                chunkPath.add_text(chunk, origin=svg.Point(horizontalOffset, lineY))
                chunkPath.convert_to_path()
                bbox = chunkPath.bbox()
                elements.append(chunkPath)
                horizontalOffset += (bbox[1].x - bbox[0].x) + postSpaces * spaceWidth

        return elements

    # Detect endcap characters and remove them, also set the endcap style accordingly
    def extractEndcaps(self, string):
        
        capChar = re.fullmatch(r"^(?P<lcap>\(|\[|\/|\\|>|<)(?P<string>.*?)(?P<rcap>>|<|\\|\/|]|\))$", string, re.DOTALL)

        if capChar != None:
            styles = {'':'', '(':'round', '[':'square', '<':'pointer', '/':'fslash', '\\':'bslash', '>':'flagtail'}
            self.leftCap = styles[capChar['lcap']]
            styles = {'':'', ')':'round', ']':'square', '>':'pointer', '/':'fslash', '\\':'bslash', '<':'flagtail'}
            self.rightCap = styles[capChar['rcap']]
            string = capChar['string']
            return string
        else:
            self.leftCap = ''
            self.rightCap = ''
            return string

    # Get the width of a space for this typeface
    # We _could_ get the space width by rendering two glyphs seperated by a space
    # and then rendering the glyphs without, and then taking the difference of 
    # the bounding boxes. I don't think it's that critical, though, so we use the
    # width of a full-stop as our proxy
    def getSpaceWidth(self, font):

        scratchPad = svg.Text()
        scratchPad.set_font(font)
        scratchPad.add_text(".")
        scratchPad.convert_to_path()
        bbox = scratchPad.bbox()
        return bbox[1].x - bbox[0].x            

def mirror_to_back(fp):
    """Turn a front-side KiBuzzard footprint into the same label on the back:
    mirror x, move F.* layers to B.*, and mirror the (hidden) texts."""
    def xy(m):
        x = float(m.group(2))
        return "({} {} {}".format(m.group(1), repr(-x) if x != 0 else "0", m.group(3))
    fp = re.sub(r"\((xy|at) (-?[\d.eE+-]+) (-?[\d.eE+-]+)", xy, fp)
    fp = re.sub(r"\(layer F\.", "(layer B.", fp)
    fp = fp.replace("(thickness 0)))", "(thickness 0)) (justify mirror))")
    return fp


class Svg2ModExportLatestCustom( Svg2ModExportLatest ):
    
    def __init__(
        self,
        svg2mod_import = Svg2ModImport(),
        file_name = None,
        center = True,
        scale_factor = 1.0,
        precision = 1.0,
        use_mm = True,
        dpi = DEFAULT_DPI,
        params = None
    ):
        self.params = params
        super( Svg2ModExportLatestCustom, self ).__init__(
            svg2mod_import,
            file_name,
            center,
            scale_factor,
            precision,
            use_mm,
            dpi,
            pads = False,
        )


    def _write_library_intro( self, cmdline ):
        self.output_file.write( """(footprint {0} (layer F.Cu) (tedit {1:8X}) (generator kibuzzard)
    (attr board_only exclude_from_pos_files exclude_from_bom)
    (descr "{2}")
    (tags "kb_params={3}")
    """.format(
                self.imported.module_name, #0
                int( round( #1
                    os.path.getctime( self.imported.file_name ) if self.imported.file_name else time.time()
                ) ),
                "Generated with KiBuzzard", #2
                self.params, #3
            )
        )
    
    def _write_module_header(
        self, label_size, label_pen,
        reference_y, value_y, front,
    ):
        super()._write_module_header(0, 0, reference_y, value_y, front)

    


class Svg2Points( Svg2ModExport ):
    ''' A child of Svg2ModExport that implements
    specific functionality for creating points to render
    '''

    layer_map = {
        #'inkscape-name' : [ kicad-front, kicad-back ],
        'F.Cu' : [ 15, 15 ],
        'B.Cu' : [ 0, 0 ],
        'F.Adhes' : [ 17, 17 ],
        'B.Adhes' : [ 16, 16 ],
        'F.Paste' : [ 19, 19 ],
        'B.Paste' : [ 18, 18 ],
        'F.SilkS' : [ 21, 21 ],
        'B.SilkS' : [ 20, 20 ],
        'F.Mask' : [ 23, 23 ],
        'B.Mask' : [ 22, 22 ],
        'Dwgs.User' : [ 24, 24 ],
        'Cmts.User' : [ 25, 25 ],
        'Eco1.User' : [ 26, 26 ],
        'Eco2.User' : [ 27, 27 ],
        'Edge.Cuts' : [ 28, 28 ],
    }


    #------------------------------------------------------------------------

    def __init__(
        self,
        svg2mod_import = Svg2ModImport(),
        file_name = None,
        center = True,
        scale_factor = 1.0,
        precision = 20.0,
        use_mm = True,
        dpi = DEFAULT_DPI,
    ):
        super( Svg2Points, self ).__init__(
            svg2mod_import,
            file_name,
            center,
            scale_factor,
            precision,
            use_mm,
            dpi,
            pads = False,
        )

        self.include_reverse = False
        self.polys = []


    #------------------------------------------------------------------------

    def _get_layer_name( self, item_name, name, front ):

        layer_info = self.layer_map[ name ]
        layer = layer_info[ 0 ]
        if not front and layer_info[ 1 ] is not None:
            layer = layer_info[ 1 ]

        return layer


    #------------------------------------------------------------------------

    def _get_module_name( self, front = None ):

        if self.include_reverse and not front:
            return self.imported.module_name + "-rev"

        return self.imported.module_name


    #------------------------------------------------------------------------

    def _write_library_intro( self, cmdline ):
        pass
    
    #------------------------------------------------------------------------

    def _write_module_header(
        self, label_size, label_pen,
        reference_y, value_y, front,
    ):
        pass


    #------------------------------------------------------------------------

    def _write_module_footer( self, front ):
        pass


    #------------------------------------------------------------------------

    def _write_modules( self ):
        self._write_module( front = True )

        if self.include_reverse:
            self._write_module( front = False )



    #------------------------------------------------------------------------

    def _write_polygon( self, points, layer, fill, stroke, stroke_width ):

        if len(points) > 2:
            self._write_polygon_filled(
                points, layer
            )
            return
 
        if len(points) < 3:
            print("  Not writing non-polygon with no stroke.")
        else:
            print("  Polygon has no stroke or fill. Skipping.")


    #------------------------------------------------------------------------

    def _write_polygon_footer( self, layer, stroke_width ):
        pass


    #------------------------------------------------------------------------

    def _write_polygon_header( self, points, layer ):
        self.polys.append([])
        pass


    #------------------------------------------------------------------------

    def _write_polygon_point( self, point ):
        self.polys[-1].append(point)


    #------------------------------------------------------------------------

    def _write_polygon_segment( self, p, q, layer, stroke_width ):
        self._write_polygon_point(p)
        self._write_polygon_point(q)


    def _write_thru_hole( self, circle, layer ):
        pass

