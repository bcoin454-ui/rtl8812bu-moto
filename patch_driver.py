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

def patch_debug():
    # cfg80211 change_iface checkpoints
    path = 'os_dep/linux/ioctl_cfg80211.c'
    src = open(path).read()
    reps = [
        ("\tu8 change = _FALSE;\n", "\tu8 change = _FALSE;\n\n\tpr_info(\"RTWDBG change_iface enter type=%d\\n\", type);\n\tmsleep(50);\n"),
        ("\tif (netdev_open(ndev) != 0) {", "\tpr_info(\"RTWDBG change_iface -> netdev_open\\n\");\n\tmsleep(50);\n\tif (netdev_open(ndev) != 0) {"),
        ("\tif (_FAIL == rtw_pwr_wakeup(padapter)) {", "\tpr_info(\"RTWDBG change_iface netdev_open done ret=%d\\n\", ret);\n\tmsleep(50);\n\tif (_FAIL == rtw_pwr_wakeup(padapter)) {"),
        ("\trtw_setopmode_cmd(padapter, networkType, RTW_CMDF_WAIT_ACK);", "\tpr_info(\"RTWDBG change_iface setopmode enter networkType=%d\\n\", networkType);\n\tmsleep(50);\n\trtw_setopmode_cmd(padapter, networkType, RTW_CMDF_WAIT_ACK);\n\tpr_info(\"RTWDBG change_iface setopmode done\\n\");\n\tmsleep(50);"),
        ("exit:\n\n\tRTW_INFO(FUNC_NDEV_FMT\" ret:%d\\n\"", "exit:\n\n\tpr_info(\"RTWDBG change_iface exit ret=%d\\n\", ret);\n\tmsleep(50);\n\tRTW_INFO(FUNC_NDEV_FMT\" ret:%d\\n\""),
    ]
    for a,b in reps:
        if a not in src:
            print('[debug] MISS ioctl_cfg80211:', repr(a[:50]))
        src = src.replace(a,b,1)
    open(path,'w').write(src)

    # os_intfs netdev open checkpoints
    path = 'os_dep/linux/os_intfs.c'
    src = open(path).read()
    reps = [
        ("\tif (pwrctrlpriv->bInSuspend == _TRUE) {\n\t\tRTW_INFO(\" [WARN] \"",
         "\tpr_info(\"RTWDBG netdev_open enter bInSuspend=%d\\n\", pwrctrlpriv->bInSuspend);\n\tmsleep(50);\n\tif (pwrctrlpriv->bInSuspend == _TRUE) {\n\t\tRTW_INFO(\" [WARN] \""),
        ("\tRTW_INFO(FUNC_NDEV_FMT\" start\\n\", FUNC_NDEV_ARG(pnetdev));\n\n\tif (!rtw_is_hw_init_completed(padapter)) { // ips",
         "\tRTW_INFO(FUNC_NDEV_FMT\" start\\n\", FUNC_NDEV_ARG(pnetdev));\n\tpr_info(\"RTWDBG _netdev_open(NEW) enter\\n\");\n\tmsleep(50);\n\n\tif (!rtw_is_hw_init_completed(padapter)) { // ips"),
        ("\tpadapter->netif_up = _TRUE;\n\n#ifdef CONFIG_PLATFORM_INTEL_BYT",
         "\tpadapter->netif_up = _TRUE;\n\tpr_info(\"RTWDBG _netdev_open(OLD) enter bup=%d\\n\", padapter->bup);\n\tmsleep(50);\n\n#ifdef CONFIG_PLATFORM_INTEL_BYT"),
        ("\t\tstatus = rtw_hal_init(padapter);\n\t\tif (status == _FAIL)",
         "\t\tpr_info(\"RTWDBG hal_init enter\\n\");\n\t\tmsleep(50);\n\t\tstatus = rtw_hal_init(padapter);\n\t\tpr_info(\"RTWDBG hal_init ret=%d\\n\", status);\n\t\tmsleep(50);\n\t\tif (status == _FAIL)"),
        ("\t\tstatus = rtw_hal_init(padapter);\n\t\tif (status == _FAIL) {\n\t\t\tgoto netdev_open_error;\n\t\t}\n#if 0",
         "\t\tpr_info(\"RTWDBG hal_init enter\\n\");\n\t\tmsleep(50);\n\t\tstatus = rtw_hal_init(padapter);\n\t\tpr_info(\"RTWDBG hal_init ret=%d\\n\", status);\n\t\tmsleep(50);\n\t\tif (status == _FAIL) {\n\t\t\tgoto netdev_open_error;\n\t\t}\n#if 0"),
        ("\t\t\t\tnapi_enable(&padapter->napi);",
         "\t\t\t\tpr_info(\"RTWDBG napi_enable enter\\n\");\n\t\t\t\tmsleep(50);\n\t\t\t\tnapi_enable(&padapter->napi);\n\t\t\t\tpr_info(\"RTWDBG napi_enable done\\n\");\n\t\t\t\tmsleep(50);"),
        ("\t\t\t\t\t\t\tnapi_enable(&padapter->napi);",
         "\t\t\t\t\t\t\tpr_info(\"RTWDBG napi_enable enter\\n\");\n\t\t\t\t\t\t\tmsleep(50);\n\t\t\t\t\t\t\tnapi_enable(&padapter->napi);\n\t\t\t\t\t\t\tpr_info(\"RTWDBG napi_enable done\\n\");\n\t\t\t\t\t\t\tmsleep(50);"),
        ("\t\tstatus = rtw_mi_start_drv_threads(padapter);",
         "\t\tpr_info(\"RTWDBG start_drv_threads enter\\n\");\n\t\tmsleep(50);\n\t\tstatus = rtw_mi_start_drv_threads(padapter);\n\t\tpr_info(\"RTWDBG start_drv_threads ret=%d\\n\", status);\n\t\tmsleep(50);"),
        ("\t\tstatus = rtw_start_drv_threads(padapter);",
         "\t\tpr_info(\"RTWDBG start_drv_threads enter\\n\");\n\t\tmsleep(50);\n\t\tstatus = rtw_start_drv_threads(padapter);\n\t\tpr_info(\"RTWDBG start_drv_threads ret=%d\\n\", status);\n\t\tmsleep(50);"),
        ("\t\t\t\trtw_intf_start(GET_PRIMARY_ADAPTER(padapter));",
         "\t\t\t\tpr_info(\"RTWDBG intf_start enter\\n\");\n\t\t\t\tmsleep(50);\n\t\t\t\trtw_intf_start(GET_PRIMARY_ADAPTER(padapter));\n\t\t\t\tpr_info(\"RTWDBG intf_start done\\n\");\n\t\t\t\tmsleep(50);"),
        ("\t\trtw_intf_start(padapter);",
         "\t\tpr_info(\"RTWDBG intf_start enter\\n\");\n\t\tmsleep(50);\n\t\trtw_intf_start(padapter);\n\t\tpr_info(\"RTWDBG intf_start done\\n\");\n\t\tmsleep(50);"),
    ]
    for a,b in reps:
        if a not in src:
            print('[debug] MISS os_intfs:', repr(a[:60]))
        src = src.replace(a,b)
    open(path,'w').write(src)

    # hal firmware checkpoints
    path = 'hal/rtl8822b/rtl8822b_halinit.c'
    src = open(path).read()
    reps = [
        ("\thal->fw_ractrl = _FALSE;\n", "\thal->fw_ractrl = _FALSE;\n\tpr_info(\"RTWDBG rtl8822b_hal_init enter\\n\");\n\tmsleep(50);\n"),
        ("\tif (_TRUE == fw_bin)", "\tpr_info(\"RTWDBG rtl8822b fw_bin=%d\\n\", fw_bin);\n\tif (_TRUE == fw_bin)"),
    ]
    for a,b in reps:
        if a not in src:
            print('[debug] MISS halinit:', repr(a[:50]))
        src = src.replace(a,b,1)
    open(path,'w').write(src)
    print('[debug] checkpoints added')

def patch_tasklet_cfi():
    # Kernel 6.6 tasklet_action_common calls func(unsigned long) with KCFI.
    # Tasklet callbacks must match void (*)(unsigned long) exactly.
    path = 'hal/rtl8822b/usb/rtl8822bu_xmit.c'
    src = open(path).read()
    src = src.replace('static void rtl8822bu_xmit_tasklet(void *priv)',
                      'static void rtl8822bu_xmit_tasklet(unsigned long priv)', 1)
    old_init = '''	tasklet_init(&pxmitpriv->xmit_tasklet,
#if (LINUX_VERSION_CODE < KERNEL_VERSION(5, 17, 0) && !defined(RHEL92))
		     (void(*)(unsigned long))rtl8822bu_xmit_tasklet,
#else
		     (void *)rtl8822bu_xmit_tasklet,
#endif
		     (unsigned long)padapter);'''
    new_init = '''	tasklet_init(&pxmitpriv->xmit_tasklet,
		     rtl8822bu_xmit_tasklet,
		     (unsigned long)padapter);'''
    if old_init not in src:
        print('[patch] MISS xmit tasklet_init')
    src = src.replace(old_init, new_init, 1)
    open(path, 'w').write(src)

    path = 'os_dep/linux/usb_ops_linux.c'
    src = open(path).read()
    n = src.count('void usb_recv_tasklet(void *priv)')
    src = src.replace('void usb_recv_tasklet(void *priv)',
                      'void usb_recv_tasklet(unsigned long priv)')
    print('[patch] usb_recv_tasklet defs fixed:', n)
    open(path, 'w').write(src)

    path = 'include/usb_ops_linux.h'
    src = open(path).read()
    src = src.replace('void usb_recv_tasklet(void *priv);',
                      'void usb_recv_tasklet(unsigned long priv);', 1)
    open(path, 'w').write(src)

    path = 'hal/hal_hci/hal_usb.c'
    src = open(path).read()
    old_init = '''	tasklet_init(&precvpriv->recv_tasklet,
#if (LINUX_VERSION_CODE < KERNEL_VERSION(5, 17, 0) && !defined(RHEL92))
		     (void(*)(unsigned long))usb_recv_tasklet,
#else
		     (void *)usb_recv_tasklet,
#endif
		     (unsigned long)padapter);'''
    new_init = '''	tasklet_init(&precvpriv->recv_tasklet,
		     usb_recv_tasklet,
		     (unsigned long)padapter);'''
    if old_init not in src:
        print('[patch] MISS recv tasklet_init')
    src = src.replace(old_init, new_init, 1)
    open(path, 'w').write(src)

    path = 'core/mesh/rtw_mesh.c'
    src = open(path).read()
    src = src.replace('static void mpath_tx_tasklet_hdl(void *priv)',
                      'static void mpath_tx_tasklet_hdl(unsigned long priv)', 1)
    old_init = '''	tasklet_init(&minfo->mpath_tx_tasklet
		, (void(*)(unsigned long))mpath_tx_tasklet_hdl
		, (unsigned long)adapter);'''
    new_init = '''	tasklet_init(&minfo->mpath_tx_tasklet
		, mpath_tx_tasklet_hdl
		, (unsigned long)adapter);'''
    if old_init not in src:
        print('[patch] MISS mesh tasklet_init')
    src = src.replace(old_init, new_init, 1)
    open(path, 'w').write(src)
    print('[patch] tasklet CFI signatures fixed')

def _replace_in_func(src, sig, pairs):
    start = src.index(sig)
    brace = src.index('{', start)
    depth = 0
    i = brace
    while i < len(src):
        if src[i] == '{':
            depth += 1
        elif src[i] == '}':
            depth -= 1
            if depth == 0:
                break
        i += 1
    body = src[brace:i+1]
    for a, b in pairs:
        if a not in body:
            print('[ndo] MISS inside', sig, repr(a))
        body = body.replace(a, b)
    return src[:start] + sig + src[start+len(sig):brace] + body + src[i+1:]

def patch_ndo_signatures():
    path = 'os_dep/linux/ioctl_cfg80211.c'
    src = open(path).read()
    sig = 'static int rtw_cfg80211_monitor_if_xmit_entry(struct sk_buff *skb, struct net_device *ndev)'
    newsig = 'static netdev_tx_t rtw_cfg80211_monitor_if_xmit_entry(struct sk_buff *skb, struct net_device *ndev)'
    if sig in src:
        start = src.index(sig)
        brace = src.index('{', start)
        depth = 0; i = brace
        while i < len(src):
            if src[i] == '{': depth += 1
            elif src[i] == '}':
                depth -= 1
                if depth == 0: break
            i += 1
        body = src[brace:i+1]
        body = body.replace('return ret;', 'return NETDEV_TX_OK;')
        body = body.replace('return 0;', 'return NETDEV_TX_OK;')
        src = src[:start] + newsig + src[start+len(sig):brace] + body + src[i+1:]
        open(path, 'w').write(src)
        print('[patch] monitor if xmit -> netdev_tx_t')
    else:
        print('[patch] MISS monitor xmit sig')

    path = 'os_dep/linux/xmit_linux.c'
    src = open(path).read()
    sig = 'int rtw_xmit_entry(_pkt *pkt, _nic_hdl pnetdev)'
    newsig = 'netdev_tx_t rtw_xmit_entry(_pkt *pkt, _nic_hdl pnetdev)'
    if sig in src:
        start = src.index(sig)
        brace = src.index('{', start)
        depth = 0; i = brace
        while i < len(src):
            if src[i] == '{': depth += 1
            elif src[i] == '}':
                depth -= 1
                if depth == 0: break
            i += 1
        body = src[brace:i+1]
        body = body.replace('return ret;', 'return (netdev_tx_t)ret;')
        src = src[:start] + newsig + src[start+len(sig):brace] + body + src[i+1:]
        open(path, 'w').write(src)
        print('[patch] rtw_xmit_entry -> netdev_tx_t')
    else:
        print('[patch] MISS rtw_xmit_entry sig')

    path = 'include/xmit_osdep.h'
    src = open(path).read()
    n = src.count('extern int rtw_xmit_entry(_pkt *pkt, _nic_hdl pnetdev);')
    src = src.replace('extern int rtw_xmit_entry(_pkt *pkt, _nic_hdl pnetdev);',
                      'extern netdev_tx_t rtw_xmit_entry(_pkt *pkt, _nic_hdl pnetdev);')
    open(path, 'w').write(src)
    print('[patch] rtw_xmit_entry prototypes fixed:', n)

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
    patch_tasklet_cfi()
    patch_ndo_signatures()
    print('[patch] done')
