#!/usr/bin/env python3
"""Categorize installed launcher/third-party apps and emit markdown/csv/json."""
import argparse
import csv
import json
import os

CATEGORIES = [
    'AI 助手',
    '社交通讯',
    '影音娱乐',
    '游戏',
    '阅读社区',
    '购物消费',
    '生活服务',
    '出行旅行',
    '金融支付',
    '工作学习',
    '智能硬件',
    '系统工具',
    '未分类',
]

# package -> category
MAP = {}

def add(cat, packages):
    for p in packages.split():
        MAP[p] = cat

add('AI 助手', '''
com.openai.chatgpt ai.x.grok ai.x.grok.bot com.google.android.apps.bard
com.deepseek.chat com.aliyun.tongyi com.larus.nova com.tencent.hunyuan.app.chat
''')

add('社交通讯', '''
com.tencent.mm com.tencent.mobileqq org.telegram.messenger com.whatsapp
jp.naver.line.android com.instagram.android com.xingin.xhs com.sina.weibo
com.twitter.android com.discord com.teamspeak.ts3client com.weilaishanhai.oopz
com.unnoo.quan com.android.mms com.android.contacts com.google.android.gm
com.microsoft.office.outlook com.tencent.androidqqmail com.android.email
com.nhn.android.mail
''')

add('影音娱乐', '''
tv.danmaku.bili com.google.android.youtube com.cctv.yangshipin.app.androidp
air.tv.douyu.android com.duowan.kiwi tv.twitch.android.app com.spotify.music
com.netease.cloudmusic com.apple.android.music com.ximalaya.ting.android
org.videolan.vlc com.oumi.utility.media.hub com.predidit.kazumi
com.roitium.bbplayer com.instantbits.cast.webvideo com.ss.android.ugc.aweme
com.wxriw.lyricifymobile com.gamestar.pianoperfect studio.dugu.metronome
com.ntrack.tuner com.bilibili.studio org.moontechlab.selene
''')

add('游戏', '''
com.ea.game.pvzfree_row com.epicgames.portal com.faceit.mobile com.fiveplay
com.geoguessr.app com.gmail.joystudio808.nonogram com.healingjjam.skycastle
com.humble.SlayTheSpire com.mojang.minecraftpe com.polaris.dice
com.ustwo.mv.epicgames com.pwrd.steam.esports com.tencent.apps.valorant
com.wzf.fan sudoku.classic.easy.puzzle.free.brain com.tungsten.fcl
com.fcl.plugin.mobileglues io.bambosan.mbloader
com.valvesoftware.android.steam.community
com.valvesoftware.android.steam.friendsui com.microsoft.xboxone.smartglass
com.netease.buff com.uu898.uuhavequality com.max.xiaoheihe
''')

add('阅读社区', '''
com.zhihu.android com.douban.frodo com.baidu.tieba io.legado.app.release
com.dmzj.manhua com.reddit.frontpage
''')

add('购物消费', '''
com.taobao.taobao com.jingdong.app.mall com.xunmeng.pinduoduo
com.taobao.idlefish com.amazon.mShop.android.shopping com.einnovation.temu
com.zzkko com.wudaokou.hippo com.ikea.ikano.store com.tesco.grocery.view
com.sainsburys.gol com.lidl.eci.lidlplus cn.com.costco.membership
com.xiaomi.shop com.myunidays
''')

add('生活服务', '''
com.sankuai.meituan com.dianping.v1 com.ubercab.eats com.global.foodpanda.android
com.mcdonalds.gma.cn com.sampleapp cn.ishansong com.sf.activity
com.lalamove.huolala.client com.lianjia.beike com.sgcc.wsgw.cn com.smk
com.hanweb.android.zhejiang.activity com.greenpoint.android.mc10086.activity
com.tmri.app.main cn.damai nz.co.vista.android.movie.odeoncinemas
uk.gov.HomeOffice.ho2 wn.washnet.app net.pinpointglobal.surveyapp
com.innovatise.uobsport
''')

add('出行旅行', '''
com.autonavi.minimap com.google.android.apps.maps com.nhn.android.nmap
com.google.earth com.sdu.didi.psnger com.ubercab ee.mtakso.client
com.MobileTicket com.umetrip.android.msky.app com.Qunar ctrip.android.view
ctrip.english com.taobao.trip com.airbnb.android com.booking
net.skyscanner.android.main com.china3s.android com.rytong.airchina
com.xs2theworld.cxmobile com.hkexpress.android com.pal.train de.flixbus.app
com.firstgroup.first.bus com.utrack.nationalexpress com.tmoney.mkoreatourcard
com.mobiucare.cardreader cc.mytag.cityp com.chaochaoshishi.slytherin
com.lolaage.tbulu.tools com.yadea.smartmoto com.sundiro.honda.electric
''')

add('金融支付', '''
com.eg.android.AlipayGphone com.unionpay com.google.android.apps.walletnfcrel
com.mipay.wallet cmb.pb com.android.bankabc com.chinamworld.bocmbci
com.chinamworld.main com.icbc uk.co.hsbc.hsbcukmobilebanking co.uk.getmondo
com.grppl.android.shell.CMBlloydsTSB73 com.lebara.wallet
com.attidomobile.passwallet com.hexin.plat.android com.mtk
com.mtk.stockselection com.zxscnew com.yoomi.t1.huaxin cn.gov.tax.its
''')

add('工作学习', '''
cn.wps.moffice_eng com.microsoft.office.word com.google.android.apps.docs
com.google.android.keep md.obsidian net.gsantner.markor net.xmind.doughnut
com.yuque.mobile.android.app cn.ticktick.task com.denglin.moji com.miui.notes
com.tribab.tricount.android com.nj.wellsign com.chaoxing.mobile
cn.com.langeasy.LangEasyLexis com.eusoft.eudic com.youdao.dict
com.naver.labs.translator com.google.android.apps.translate jp.go.nict.voicetra
com.lang8.hinative com.lingkou.leetcode com.nowcoder.app.florida
cn.com.chsi.chsiapp com.cscse.app com.ombiel.campusm.bristol
edu.jhu.android.hearingnumber com.hpbr.bosszhipin com.zhaopin.social
com.tianyancha.skyeye com.github.android com.alibaba.android.rimet
com.ss.android.lark com.tencent.wemeet.app us.zoom.videomeetings
com.microsoft.teams com.vitotechnology.StarWalk2Free
''')

add('智能硬件', '''
com.bose.monet com.bshg.homeconnect.android.release.china
com.duokan.phone.remotecontroller com.gopro.smarty com.huawei.smarthome
com.leelen.community com.mi.earphone com.philips.cdp.ohc.tuscany
com.qihoo.camera com.qihoo.smart com.roborock.smart com.sony.playmemories.mobile
com.tuya.smartlifeiot com.wizconnected.wiz2 com.xiaomi.router com.xiaomi.smarthome
''')

add('系统工具', '''
com.android.settings com.android.camera com.android.calendar com.android.deskclock
com.android.fileexplorer com.android.soundrecorder com.android.browser
com.android.chrome com.microsoft.emmx com.quark.browser com.android.vending
com.xiaomi.market com.coolapk.market com.miui.gallery
com.google.android.apps.photosgo com.miui.calculator com.miui.compass
com.miui.findmy com.miui.greenguard com.miui.miservice com.miui.securityadd
com.miui.securitymanager com.miui.themestore com.miui.virtualsim
com.miui.weather2 com.miui.newhome com.miui.cleanmaster com.miui.mediaeditor
com.xiaomi.scanner
com.miui.screenrecorder com.baidu.input_mi com.xiaomi.mibrain.speech
com.google.android.inputmethod.latin com.iflytek.inputmethod
com.google.android.documentsui com.google.android.googlequicksearchbox
com.microsoft.bing com.nhn.android.search com.google.ar.lens
com.v2ray.ang com.github.kr328.clash com.sangfor.atrust com.termux
moe.shizuku.privileged.api com.omarea.vtools org.autojs.autojs
hello.litiaotiao.app com.arlosoft.macrodroid info.dvkr.screenstream
com.delphicoder.flud torrent.search.revolutionv2 org.zwanoo.android.speedtest
make.more.r2d2.cellular_z cn.tools123.nettools com.ruijie.wifim
com.jf.wifihelper im.angry.easyeuicc com.azure.authenticator
cn.cyberIdentity.certification com.oray.sunlogin bin.mt.plus
com.estrongs.android.pop net.windcloud.explorer cn.poco.jane
com.prisma3D.prisma3D io.wallpaperengine.weclient com.Twilight.app
com.agus.taiwan.calendar com.baidu.netdisk com.chinamobile.mcloud
com.mfcloudcalculate.networkdisk com.synology.DSfile com.synology.dsdrive
com.synology.projectkailash app.eduroam.geteduroam cn.i4.mobile
cn.wps.moffice_eng.xiaomi.lite com.mfashiongallery.emag
''')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--outdir', required=True)
    args = ap.parse_args()

    data = json.load(open(os.path.join(args.outdir, 'apps.json'), encoding='utf-8'))
    apps = [a for a in data['apps'] if (a['is_launcher'] or a['is_third_party']) and a.get('label')]
    groups = {c: [] for c in CATEGORIES}
    for a in apps:
        cat = MAP.get(a['package'], '未分类')
        groups[cat].append(a)

    for cat in groups:
        groups[cat].sort(key=lambda a: (-a['usage'].get('daily', {}).get('total_time_used_s', 0),
                                        a['label'] or ''))

    def daily_min(a):
        return a['usage'].get('daily', {}).get('total_time_used_s', 0) / 60

    def year_h(a):
        return a['usage'].get('yearly', {}).get('total_time_used_s', 0) / 3600

    out = {
        'device': data['device'],
        'collected_at': data['collected_at'],
        'usage_time_range': data.get('usage_time_range', {}),
        'categories': {
            cat: [
                {
                    'package': a['package'],
                    'label': a['label'],
                    'daily_minutes': round(daily_min(a), 1),
                    'yearly_hours': round(year_h(a), 1),
                    'is_third_party': a['is_third_party'],
                    'has_launcher': a['is_launcher'],
                    'last_used': a['usage'].get('daily', {}).get('last_time_used', ''),
                }
                for a in items
            ] for cat, items in groups.items()
        },
    }
    with open(os.path.join(args.outdir, 'categories.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    csv_path = os.path.join(args.outdir, 'categories.csv')
    with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['category', 'label', 'package', 'daily_min', 'yearly_h',
                    'third_party', 'has_launcher', 'last_used'])
        for cat in CATEGORIES:
            for a in groups[cat]:
                w.writerow([cat, a['label'], a['package'], round(daily_min(a), 1),
                            round(year_h(a), 1), 'Y' if a['is_third_party'] else '',
                            'Y' if a['is_launcher'] else '',
                            a['usage'].get('daily', {}).get('last_time_used', '')])

    md = []
    md.append('# 小米 17 Pro 应用分类清单')
    md.append('')
    md.append('- 设备：%s / Android %s / HyperOS %s' % (
        data['device'].get('model'), data['device'].get('android_version'),
        data['device'].get('hyperos')))
    md.append('- 采集时间：%s' % data['collected_at'])
    md.append('- 覆盖：桌面应用与第三方应用共 %d 个（系统组件未列入分类）' % len(apps))
    md.append('')
    md.append('| 分类 | 应用数 | 今日使用(分) | 年累计(小时) |')
    md.append('| --- | ---: | ---: | ---: |')
    for cat in CATEGORIES:
        items = groups[cat]
        if not items:
            continue
        md.append('| %s | %d | %.0f | %.1f |' % (
            cat, len(items), sum(daily_min(a) for a in items), sum(year_h(a) for a in items)))
    md.append('')
    for cat in CATEGORIES:
        items = groups[cat]
        if not items:
            continue
        md.append('## %s（%d）' % (cat, len(items)))
        md.append('')
        md.append('| 应用 | 包名 | 今日(分) | 年累计(时) | 桌面图标 |')
        md.append('| --- | --- | ---: | ---: | :---: |')
        for a in items:
            md.append('| %s | `%s` | %.1f | %.1f | %s |' % (
                a['label'], a['package'], daily_min(a), year_h(a),
                '是' if a['is_launcher'] else '否'))
        md.append('')

    md_path = os.path.join(args.outdir, 'categories.md')
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))

    print('categorized %d apps' % len(apps))
    for cat in CATEGORIES:
        print('  %-8s %3d' % (cat, len(groups[cat])))
    print('wrote', md_path)
    print('wrote', csv_path)


if __name__ == '__main__':
    main()
