"""Shared dynamic switch policy for character-specific combat rotations."""

from src.char.BaseChar import SwitchPriority


def healer_renewal_needed(actor, current_char):
    """Use the existing burst policy's eligibility rules for buff renewal."""
    return any(
        char is not None and char is not current_char
        and char.is_healer and not char.has_buff()
        and not char.healer_full_con_switch_locked()
        and not actor.task._target_has_switch_cd(char)
        and actor.time_elapsed_accounting_for_freeze(char.last_switch_in_time) >= 10.0
        for char in actor.task.chars
    )


def burst_switch_priority(actor, base, current_char, has_intro, target_low_con):
    # Preserve existing non-normal priorities and outro allocation.
    if (base != SwitchPriority.NORMAL or has_intro or target_low_con
            or current_char is None or current_char is actor
            or actor.is_current_char or not actor.task.use_liberation
            or not actor._liberation_available
            or actor.task._target_has_switch_cd(actor)):
        return base
    if healer_renewal_needed(actor, current_char):
        return base
    return SwitchPriority.HIGH + 5


def ready_teammate_for_handoff(actor):
    # Inspect the target selected by the existing team selector.
    if (not actor.task.use_liberation or actor.task.in_liberation
            or not actor.is_current_char or actor.has_sub_dps_intro
            or actor.time_elapsed_accounting_for_freeze(actor.last_perform) < 2.5
            or actor._r_ready() or actor.get_current_con() >= 0.75
            or actor.resonance_available()):
        return False
    visible, index, _ = actor.task.in_team()
    if not visible or index != actor.index:
        return False
    actor.task.update_lib_portrait_icon()
    target = actor.task._choose_switch_target(actor, False)
    if (target is None or target is actor or target.is_healer
            or not (target.is_main_dps or target.is_sub_dps)
            or not target._liberation_available
            or target.healer_full_con_switch_locked()
            or actor.task._target_has_switch_cd(target) or target.wait_switch()):
        return False
    actor.logger.info(f'{actor}: 핵심 기술 대기 중 해방 준비 대상에게 교체 ({target})')
    return True
