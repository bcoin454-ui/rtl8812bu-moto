#!/usr/bin/env python3
"""Patch morrownr 88x2bu driver for Motorola Portov GKI 6.6.118.

- Removes VFS file helpers whose symbols (filp_open etc.) are not exported
  by the GKI kernel. The driver keeps its built-in firmware arrays and
  falls back to them when file loading reports ENOENT.
"""
import sys

def replace_func(src, sig, newbody):
    start = src.index(sig)
    brace = src.index('{', start)
    depth = 0
    i = brace
    while i < len(src):
        c = src[i]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                break
        i += 1
    return src[:start] + newbody + src[i + 1:]

def patch_osdep():
    path = 'os_dep/osdep_service.c'
    src = open(path).read()

    src = replace_func(src, 'static int openFile(', '''static int openFile(struct file **fpp, const char *path, int flag, int mode)
{
	(void)path; (void)flag; (void)mode;
	*fpp = NULL;
	return -ENOENT;
}''')

    src = replace_func(src, 'static int closeFile(', '''static int closeFile(struct file *fp)
{
	(void)fp;
	return 0;
}''')

    src = replace_func(src, 'static int readFile(', '''static int readFile(struct file *fp, char *buf, int len)
{
	(void)fp; (void)buf; (void)len;
	return -EOPNOTSUPP;
}''')

    src = replace_func(src, 'static int writeFile(', '''static int writeFile(struct file *fp, char *buf, int len)
{
	(void)fp; (void)buf; (void)len;
	return -EOPNOTSUPP;
}''')

    src = replace_func(src, 'static int isDirReadable(', '''static int isDirReadable(const char *pathname, u32 *sz)
{
	(void)pathname; (void)sz;
	return -ENOENT;
}''')

    src = replace_func(src, 'static int isFileReadable(', '''static int isFileReadable(const char *path, u32 *sz)
{
	(void)path; (void)sz;
	return -ENOENT;
}''')

    open(path, 'w').write(src)
    print('[patch] osdep_service.c file helpers stubbed')

def patch_wlan_util():
    path = 'core/rtw_wlan_util.c'
    src = open(path).read()
    old = 'fp = filp_open("/data/misc/wifi/wpa_supplicant.conf", O_RDONLY,  0644);'
    if old in src:
        src = src.replace(old, 'fp = ERR_PTR(-ENOENT);')
        open(path, 'w').write(src)
        print('[patch] wlan_util.c wpa_supplicant.conf read disabled')
    else:
        print('[patch] wlan_util.c pattern not found (ok)')

def patch_makefile():
    path = 'Makefile'
    src = open(path).read()
    reps = [
        ('CONFIG_POWER_SAVING = y', 'CONFIG_POWER_SAVING = n'),
        ('CONFIG_WIFI_MONITOR = n', 'CONFIG_WIFI_MONITOR = y'),
        ('CONFIG_CONCURRENT_MODE = y', 'CONFIG_CONCURRENT_MODE = n'),
        ('CONFIG_RTW_DEBUG = y', 'CONFIG_RTW_DEBUG = n'),
        ('-Wno-stringop-overread', '-Wno-unknown-warning-option'),
        ('-Werror', ''),
    ]
    for a, b in reps:
        if a in src:
            src = src.replace(a, b)
            print('[patch] Makefile %r -> %r' % (a, b))
    open(path, 'w').write(src)

def patch_cfg80211_layout_assert():
    path = 'os_dep/linux/ioctl_cfg80211.c'
    src = open(path).read()
    marker = 'static struct cfg80211_ops rtw_cfg80211_ops = {'
    assert marker in src
    chk = (
        '_Static_assert(sizeof(struct cfg80211_ops) == 1032,\n'
        '\t       "cfg80211_ops must match vendor cfg80211 (CONFIG_NL80211_TESTMODE)");\n'
        '_Static_assert(sizeof(struct wiphy) == 1536, "wiphy layout mismatch");\n'
        '_Static_assert(sizeof(struct wireless_dev) == 1240, "wireless_dev layout mismatch");\n\n'
        + marker
    )
    if 'cfg80211_ops must match vendor cfg80211' not in src:
        src = src.replace(marker, chk, 1)
        open(path, 'w').write(src)
        print('[patch] cfg80211 struct layout asserts added')

if __name__ == '__main__':
    patch_makefile()
    patch_osdep()
    patch_wlan_util()
    patch_cfg80211_layout_assert()
    print('[patch] done')
