if __name__ == '__main__':
    import sys

    if sys.platform == 'darwin' and sys.argv[1:2] == ['--macos-child-agent']:
        from ok.child_session.macos_agent import main as agent_main
        raise SystemExit(agent_main(sys.argv[2:]))

    import logging
    import pyappify

    # Older CMD-only updaters write only inside data/apps/ok-ww.
    if hasattr(pyappify, 'install_portable_launcher') and pyappify.is_package_install():
        try:
            pyappify.install_portable_launcher()
        except (OSError, RuntimeError, ValueError) as error:
            logging.warning("Unable to install the portable launcher. The CMD still works. %s", error)

    from config import config
    from ok import OK

    ok = OK(config)
    ok.start()
