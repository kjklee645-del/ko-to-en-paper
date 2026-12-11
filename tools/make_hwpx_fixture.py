"""Write a small synthetic Korean .hwpx for the script tests (tests/hwpx_test.py).

Everything is written here; no Hangul template is needed. The header holds only what the
scripts read (character shapes and styles), so the file is for testing the scripts, not
for opening in Hangul. The body has a page header, headings, bold and superscript runs,
a tab and a line break, an equation, a memo, a footnote, a table with a caption and
auto-number, an English paragraph, a line layout cache on every paragraph, a saved caret
position and a Korean preview text.

  python tools/make_hwpx_fixture.py OUT.hwpx
"""
import sys
import zipfile
from pathlib import Path

NS = ('xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" '
      'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" '
      'xmlns:hp10="http://www.hancom.co.kr/hwpml/2016/paragraph" '
      'xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
      'xmlns:hc="http://www.hancom.co.kr/hwpml/2011/core" '
      'xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head"')
DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'


def char_pr(cid, extra=""):
    return (f'<hh:charPr id="{cid}" height="1000" textColor="#000000" shadeColor="none" useFontSpace="0" '
            f'useKerning="0" symMark="NONE" borderFillIDRef="1"><hh:fontRef hangul="0" latin="0" hanja="0" '
            f'japanese="0" other="0" symbol="0" user="0"/>{extra}<hh:underline type="NONE" shape="SOLID" '
            f'color="#000000"/></hh:charPr>')


def style(sid, name, eng):
    return (f'<hh:style id="{sid}" type="PARA" name="{name}" engName="{eng}" paraPrIDRef="0" charPrIDRef="0" '
            f'nextStyleIDRef="0" langID="1042" lockForm="0"/>')


HEADER = (DECL + f'<hh:head {NS} version="1.4" secCnt="1"><hh:beginNum page="1" footnote="1" endnote="1" pic="1" '
          'tbl="1" equation="1"/><hh:refList><hh:charProperties itemCnt="4">'
          + char_pr(0) + char_pr(7, "<hh:bold/>") + char_pr(8, "<hh:supscript/>") + char_pr(9, "<hh:italic/>")
          + '</hh:charProperties><hh:styles itemCnt="5">'
          + style(0, "바탕글", "Normal") + style(14, "머리말", "Header") + style(15, "각주", "Footnote")
          + style(17, "메모", "Memo") + style(22, "캡션", "Caption")
          + '</hh:styles></hh:refList></hh:head>')

LSEG = ('<hp:linesegarray><hp:lineseg textpos="0" vertpos="0" vertsize="1000" textheight="1000" baseline="850" '
        'spacing="600" horzpos="0" horzsize="42520" flags="393216"/></hp:linesegarray>')
SUB = ('<hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="TOP" linkListIDRef="0" '
       'linkListNextIDRef="0" textWidth="0" textHeight="0" hasTextRef="0" hasNumRef="0">{paras}</hp:subList>')


def para(style_id, runs):
    return (f'<hp:p id="0" paraPrIDRef="0" styleIDRef="{style_id}" pageBreak="0" columnBreak="0" merged="0">'
            f'{runs}{LSEG}</hp:p>')


def r(text, cp=0):
    return f'<hp:run charPrIDRef="{cp}"><hp:t>{text}</hp:t></hp:run>'


def cell(row, col, text):
    return ('<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="1">'
            + SUB.format(paras=para(0, r(text)))
            + f'<hp:cellAddr colAddr="{col}" rowAddr="{row}"/><hp:cellSpan colSpan="1" rowSpan="1"/>'
            '<hp:cellSz width="10000" height="1000"/><hp:cellMargin left="510" right="510" top="141" bottom="141"/></hp:tc>')


SEC_PR = ('<hp:secPr id="" textDirection="HORIZONTAL" spaceColumns="1134" tabStop="8000" tabStopVal="4000" '
          'tabStopUnit="HWPUNIT" outlineShapeIDRef="1" memoShapeIDRef="0" textVerticalWidthHead="0" masterPageCnt="0">'
          '<hp:grid lineGrid="0" charGrid="0" wonggojiFormat="0"/><hp:startNum pageStartsOn="BOTH" page="0" pic="0" '
          'tbl="0" equation="0"/><hp:pagePr landscape="WIDELY" width="59528" height="84186" gutterType="LEFT_ONLY">'
          '<hp:margin header="4252" footer="4252" gutter="0" left="8504" right="8504" top="5668" bottom="4252"/>'
          '</hp:pagePr></hp:secPr>')
COL_PR = '<hp:ctrl><hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="1" sameSz="1" sameGap="0"/></hp:ctrl>'
PAGE_HEADER = ('<hp:ctrl><hp:header id="1" applyPageType="BOTH">' + SUB.format(paras=para(14, r("교통연구 제1권")))
               + '</hp:header></hp:ctrl>')
CAPTION = ('<hp:caption side="TOP" fullSz="0" width="8504" gap="850" lastWidth="20000">'
           + SUB.format(paras=para(22, '<hp:run charPrIDRef="0"><hp:t>표 </hp:t><hp:ctrl><hp:autoNum num="1" numType="TABLE">'
                                       '<hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar="" supscript="0"/>'
                                       '</hp:autoNum></hp:ctrl><hp:t>. 교차로별 지체시간</hp:t></hp:run>'))
           + '</hp:caption>')
TABLE = ('<hp:run charPrIDRef="0"><hp:tbl id="1" zOrder="0" numberingType="TABLE" textWrap="TOP_AND_BOTTOM" '
         'textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" pageBreak="CELL" repeatHeader="1" rowCnt="2" colCnt="2" '
         'cellSpacing="0" borderFillIDRef="1" noAdjust="0"><hp:sz width="20000" widthRelTo="ABSOLUTE" height="2000" '
         'heightRelTo="ABSOLUTE" protect="0"/><hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" '
         'allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="LEFT" '
         'vertOffset="0" horzOffset="0"/><hp:outMargin left="283" right="283" top="283" bottom="283"/>' + CAPTION
         + '<hp:inMargin left="510" right="510" top="141" bottom="141"/>'
         '<hp:tr>' + cell(0, 0, "구분") + cell(0, 1, "지체시간(초)") + '</hp:tr>'
         '<hp:tr>' + cell(1, 0, "신호교차로 A") + cell(1, 1, "32.5") + '</hp:tr></hp:tbl></hp:run>')
EQUATION = ('<hp:run charPrIDRef="0"><hp:equation id="2" zOrder="1" numberingType="EQUATION" textWrap="TOP_AND_BOTTOM" '
            'textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" version="Equation Version 60" baseLine="85" '
            'textColor="#000000" baseUnit="1000" lineMode="CHAR" font="HYhwpEQ"><hp:sz width="3000" '
            'widthRelTo="ABSOLUTE" height="1100" heightRelTo="ABSOLUTE" protect="0"/><hp:pos treatAsChar="1" '
            'affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="PARA" '
            'vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/><hp:outMargin left="56" right="56" top="0" '
            'bottom="0"/><hp:script>q = k v</hp:script></hp:equation></hp:run>')
FOOTNOTE = ('<hp:run charPrIDRef="0"><hp:ctrl><hp:footNote number="1" suffixChar="41" instId="1">'
            + SUB.format(paras=para(15, '<hp:run charPrIDRef="0"><hp:ctrl><hp:autoNum num="1" numType="FOOTNOTE">'
                                        '<hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/>'
                                        '</hp:autoNum></hp:ctrl><hp:t> 자료는 2024년 3월에 수집하였다.</hp:t></hp:run>'))
            + '</hp:footNote></hp:ctrl></hp:run>')
MEMO_BEGIN = ('<hp:run charPrIDRef="0"><hp:ctrl><hp:fieldBegin id="9" type="MEMO" name="" editable="1" dirty="0" '
              'zorder="1" fieldid="623865189">' + SUB.format(paras=para(17, r("이 문장은 다시 확인할 것")))
              + '</hp:fieldBegin></hp:ctrl></hp:run>')
MEMO_END = '<hp:run charPrIDRef="0"><hp:ctrl><hp:fieldEnd beginIDRef="9" fieldid="623865189"/></hp:ctrl></hp:run>'

BODY = (
    para(0, f'<hp:run charPrIDRef="0">{SEC_PR}{COL_PR}</hp:run><hp:run charPrIDRef="0">{PAGE_HEADER}</hp:run>' + r("1. 서론"))
    + para(0, r("미시적 교통 시뮬레이션은 ") + r("신호교차로", 7) + r(" 운영 평가에 널리 쓰인다. 평균 지체시간은 30초 이상 증가하였다")
           + r("2", 8) + '<hp:run charPrIDRef="0"><hp:t>.<hp:tab width="4000" leader="0" type="1"/>다음 줄<hp:lineBreak/>계속된다.</hp:t></hp:run>')
    + para(0, r("교통량은 다음 식으로 구한다: ") + EQUATION + r(" 여기서 k는 밀도이다."))
    + para(0, r("본 연구는 ") + MEMO_BEGIN + r("실측 자료") + MEMO_END + r("를 사용하였다") + FOOTNOTE + r("."))
    + para(0, TABLE)
    + para(0, r("This English sentence stays as it is."))
)
SECTION = DECL + f'<hs:sec {NS}>' + BODY + '</hs:sec>'

PARTS = [
    ("mimetype", b"application/hwp+zip", zipfile.ZIP_STORED),
    ("version.xml", (DECL + '<hv:HCFVersion xmlns:hv="http://www.hancom.co.kr/hwpml/2011/version" '
                     'tagetApplication="WORDPROCESSOR" major="5" minor="1" micro="1" buildNumber="0" os="1" '
                     'xmlVersion="1.4" application="synthetic test file" appVersion="0"/>').encode("utf-8"), zipfile.ZIP_DEFLATED),
    ("Contents/header.xml", HEADER.encode("utf-8"), zipfile.ZIP_DEFLATED),
    ("Contents/section0.xml", SECTION.encode("utf-8"), zipfile.ZIP_DEFLATED),
    ("Preview/PrvText.txt", "1. 서론\r\n미시적 교통 시뮬레이션은 신호교차로 운영 평가에 널리 쓰인다.\r\n".encode("utf-8"), zipfile.ZIP_DEFLATED),
    ("settings.xml", (DECL + '<ha:HWPApplicationSetting xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app">'
                      '<ha:CaretPosition listIDRef="0" paraIDRef="5" pos="12"/></ha:HWPApplicationSetting>').encode("utf-8"), zipfile.ZIP_DEFLATED),
    ("META-INF/container.xml", (DECL + '<ocf:container xmlns:ocf="urn:oasis:names:tc:opendocument:xmlns:container">'
                                '<ocf:rootfiles><ocf:rootfile full-path="Contents/content.hpf" '
                                'media-type="application/hwpml-package+xml"/><ocf:rootfile full-path="Preview/PrvText.txt" '
                                'media-type="text/plain"/></ocf:rootfiles></ocf:container>').encode("utf-8"), zipfile.ZIP_DEFLATED),
    ("Contents/content.hpf", (DECL + '<opf:package xmlns:opf="http://www.idpf.org/2007/opf/" version="" unique-identifier="" '
                              'id=""><opf:metadata><opf:title/><opf:language>ko</opf:language></opf:metadata><opf:manifest>'
                              '<opf:item id="header" href="Contents/header.xml" media-type="application/xml"/>'
                              '<opf:item id="section0" href="Contents/section0.xml" media-type="application/xml"/>'
                              '<opf:item id="settings" href="settings.xml" media-type="application/xml"/></opf:manifest>'
                              '<opf:spine><opf:itemref idref="header" linear="yes"/><opf:itemref idref="section0" '
                              'linear="yes"/></opf:spine></opf:package>').encode("utf-8"), zipfile.ZIP_DEFLATED),
]


def main(out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w") as z:
        for name, data, method in PARTS:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = method
            z.writestr(info, data)
    print("wrote", out)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "sample_ko.hwpx"))
