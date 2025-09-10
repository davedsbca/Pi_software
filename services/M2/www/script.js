$.nbspad = function(value, width) {
  var result = value.toString();
  var count = width - result.length;
  result = result.replace(/ /g, '&nbsp;');
  while (count > 0) {
    result = '&nbsp;' + result;
    count--;
  }
  return result;
};

function formatToFixed2(value) {
  return (Math.round(value * 100) / 100).toFixed(2);
};

function formatToFixed3(value) {
  return (Math.round(value * 1000) / 1000).toFixed(3);
};

$(document).ready(function() {

  const serviceURL = 'http://' + window.location.hostname;
  $('table.editable').editableTableWidget();

  const statusURL = serviceURL + '/status';
  const $statusTable = $('table#Status');
  const $statusSoftwareVersion = $('td.sw_version', $statusTable);
  const $statusFirmwareVersion = $('td.fw_version', $statusTable);
  const $statusTime = $('td.time', $statusTable);
  const $statusUptime = $('td.uptime', $statusTable);
  const $statusMemTotal = $('td.mem_total', $statusTable);
  const $statusMemFree = $('td.mem_free', $statusTable);
  const $statusMemAvailable = $('td.mem_available', $statusTable);
  const $statusSwapTotal = $('td.swap_total', $statusTable);
  const $statusSwapFree = $('td.swap_free', $statusTable);
  const $statusLoadAvg1Min = $('td.loadavg_1min', $statusTable);
  const $statusLoadAvg5Min = $('td.loadavg_5min', $statusTable);
  const $statusLoadAvg15Min = $('td.loadavg_15min', $statusTable);
  const $statusCPUTemp = $('td.cpu_temp', $statusTable);

  function refreshStatus() {
    $.getJSON(statusURL, function(data) {
      $statusSoftwareVersion.html(data.software);
      $statusFirmwareVersion.html(data.firmware);
      $statusTime.html(data.time);
      $statusUptime.html(data.uptime);
      $statusMemTotal.html(data.mem_total);
      $statusMemFree.html(data.mem_free);
      $statusMemAvailable.html(data.mem_avail);
      $statusSwapTotal.html(data.swap_total);
      $statusSwapFree.html(data.swap_free);
      $statusLoadAvg1Min.html(data.load_avg_1m);
      $statusLoadAvg5Min.html(data.load_avg_5m);
      $statusLoadAvg15Min.html(data.load_avg_15m);
      $statusCPUTemp.html(data.cpu_temp);
    });
  }

  $('button#StatusRefresh', $statusTable).click(function() {
    refreshStatus();
  });

  const $m2Table = $('table#m2_nfo');
  const $m2Focus = $('td.m2_focus', $m2Table);
  const $m2Pitch = $('td.m2_pitch', $m2Table);
  const $m2Roll = $('td.m2_roll', $m2Table);
  const $m2AtNegativeLimit = $('td.m2_nlm', $m2Table);
  const $m2AtPositiveLimit = $('td.m2_plm', $m2Table);
  const $m2Homed = $('td.m2_homed', $m2Table);
  const $m2Moving = $('td.m2_moving', $m2Table);

  const $tempsTable = $('table#m2_temps');
  const $tempIR1 = $('td.ir1_temp', $tempsTable);
  const $tempIR2 = $('td.ir2_temp', $tempsTable);
  const $tempIR3 = $('td.ir3_temp', $tempsTable);
  const $tempMotherboard = $('td.mb_temp', $tempsTable);
  const $tempOTATrussNode = $('td.otatn_temp', $tempsTable);
  const $tempOTAMidTrussAir = $('td.otamt_temp', $tempsTable);

  const $fanTable = $('table#m2_fan');
  const $fanLevel = $('td.fan_level', $fanTable);
  const $fanRPM = $('td.fan_rpm', $fanTable);

  const $poleTable = $('table#pole');
  const $poleNegativeLimit = $('td.pole_nlm', $poleTable)
  const $poleAtNegativeLimit = $('td.pole_at_nlm', $poleTable)
  const $polePositiveLimit = $('td.pole_plm', $poleTable)
  const $poleAtPositiveLimit = $('td.pole_at_plm', $poleTable)
  const $polePosition = $('td.pole_pos', $poleTable)
  const $poleMoveToPos = $('td.pole_goto', $poleTable);

  const $poleLeftTable = $('table#pole_left');
  const $poleLeftNegativeLimit = $('td.pole_nlm', $poleLeftTable)
  const $poleLeftAtNegativeLimit = $('td.pole_at_nlm', $poleLeftTable)
  const $poleLeftPositiveLimit = $('td.pole_plm', $poleLeftTable)
  const $poleLeftAtPositiveLimit = $('td.pole_at_plm', $poleLeftTable)
  const $poleLeftPosition = $('td.pole_pos', $poleLeftTable)
  const $poleLeftMoveToPos = $('td.pole_goto', $poleLeftTable);

  const $poleRightTable = $('table#pole_right');
  const $poleRightNegativeLimit = $('td.pole_nlm', $poleRightTable)
  const $poleRightAtNegativeLimit = $('td.pole_at_nlm', $poleRightTable)
  const $poleRightPositiveLimit = $('td.pole_plm', $poleRightTable)
  const $poleRightAtPositiveLimit = $('td.pole_at_plm', $poleRightTable)
  const $poleRightPosition = $('td.pole_pos', $poleRightTable)
  const $poleRightMoveToPos = $('td.pole_goto', $poleRightTable);

  const m2URL = serviceURL + '/m2/position';
  const m2PoleLimitsURL = serviceURL + '/m2/pole-limits';
  const $m2ErrMsg = $('table#M2 td.m2_err_msg');
  const $m2RefreshBtn = $('button#m2_refresh', $m2Table);
  const $m2PositionTable = $('table#m2_ctl');
  const $poleErrMsg = $('table#M2 td.pole_err_msg');

  function updatePosition(m2) {
    $m2Focus.html(formatToFixed3(m2.focus));
    $m2Pitch.html(formatToFixed3(m2.pitch));
    $m2Roll.html(formatToFixed3(m2.roll));
    const pole = m2.pole;
    $polePosition.html(formatToFixed3(pole.position));
    var m2_negative_limit = pole.negative_limit
    $poleAtNegativeLimit.html(pole.negative_limit.toString());
    var m2_positive_limit = pole.positive_limit
    $poleAtPositiveLimit.html(pole.positive_limit.toString());
    const pole_left = m2.pole_left;
    $poleLeftPosition.html(formatToFixed3(pole_left.position));
    m2_negative_limit ||= pole_left.negative_limit
    $poleLeftAtNegativeLimit.html(pole_left.negative_limit.toString());
    m2_positive_limit ||= pole_left.positive_limit
    $poleLeftAtPositiveLimit.html(pole_left.positive_limit.toString());
    const pole_right = m2.pole_right;
    $poleRightPosition.html(formatToFixed3(pole_right.position));
    m2_negative_limit ||= pole_right.negative_limit
    $poleRightAtNegativeLimit.html(pole_right.negative_limit.toString());
    m2_positive_limit ||= pole_right.positive_limit
    $poleRightAtPositiveLimit.html(pole_right.positive_limit.toString());
    $m2AtNegativeLimit.html(m2_negative_limit.toString());
    $m2AtPositiveLimit.html(m2_positive_limit.toString());
    $m2Homed.html(m2.homed.toString());
    $m2Moving.html(m2.moving.toString());
  }

  function updatePoleLimits() {
    $.getJSON(m2PoleLimitsURL, function(data) {
      const m2 = data.m2;
      const pole = m2.pole;
      $poleNegativeLimit.html(formatToFixed3(pole.negative_limit));
      $polePositiveLimit.html(formatToFixed3(pole.positive_limit));
      const pole_left = m2.pole_left;
      $poleLeftNegativeLimit.html(formatToFixed3(pole_left.negative_limit));
      $poleLeftPositiveLimit.html(formatToFixed3(pole_left.positive_limit));
      const pole_right = m2.pole_right;
      $poleRightNegativeLimit.html(formatToFixed3(pole_right.negative_limit));
      $poleRightPositiveLimit.html(formatToFixed3(pole_right.positive_limit));
    });
  }

  function pollPosition() {
    $.getJSON(m2URL, function(data) {
      const m2 = data.m2;
      updatePosition(m2);
      if (m2.moving) {
        setTimeout(pollPosition, 1000);
      } else {
        updatePoleLimits();
        $m2ErrMsg.html('&nbsp;');
        $m2RefreshBtn.prop('disabled', false);
      }
    });
  }

  function refreshPosition() {
    $m2RefreshBtn.prop('disabled', true);
    pollPosition();  
  }

  $m2RefreshBtn.click(function() {
    refreshPosition();
  });

  const setFocusURL = serviceURL + '/m2/focus';
  const $focusPosition = $('td.focus_goto', $m2PositionTable);

  function setFocus() {
    const focusData = JSON.stringify( { m2: { focus: parseFloat($focusPosition.html()) } } );
    $.ajax({
      url: setFocusURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: focusData,
      success: function(result) {
        refreshPosition();
      },
      error: function(result) {
        $m2ErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $('button#focus_goto', $m2PositionTable).click(function() {
    setFocus();
  });

  const setPitchURL = serviceURL + '/m2/pitch';
  const $pitch = $('td.pitch_goto', $m2PositionTable);

  function setPitch() {
    const pitchData = JSON.stringify( { m2: { pitch: parseFloat($pitch.html()) } } );
    $.ajax({
      url: setPitchURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: pitchData,
      success: function(result) {
        refreshPosition();
      },
      error: function(result) {
        $m2ErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $('button#pitch_goto', $m2PositionTable).click(function() {
    setPitch();
  });

  const setRollURL = serviceURL + '/m2/roll';
  const $roll = $('td.roll_goto', $m2PositionTable);

  function setRoll() {
    const rollData = JSON.stringify( { m2: { roll: parseFloat($roll.html()) } } );
    $.ajax({
      url: setRollURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: rollData,
      success: function(result) {
        refreshPosition();
      },
      error: function(result) {
        $m2ErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $('button#roll_goto', $m2PositionTable).click(function() {
    setRoll();
  });

  const m2HomeURL = serviceURL + '/m2/homed';
  const m2HomeData = JSON.stringify( { m2: { homed: true } } );

  function homeM2() {
    $.ajax({
      url: m2HomeURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: m2HomeData,
      success: function(result) {
        refreshPosition();
      },
      error: function(result) {
        $m2ErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $('button#m2_home', $m2PositionTable).click(function() {
    homeM2();
  });

  const m2TempsURL = serviceURL + '/m2/temperatures';

  function refreshTemperatures() {
    $.getJSON(m2TempsURL, function(data) {
      const m2 = data.m2;
      $tempIR1.html(formatToFixed3(m2.ir1_degc));
      $tempIR2.html(formatToFixed3(m2.ir2_degc));
      $tempIR3.html(formatToFixed3(m2.ir3_degc));
      $tempMotherboard.html(formatToFixed3(m2.board_degc));
      $tempOTATrussNode.html(formatToFixed3(m2.ota_truss_node_degc));
      $tempOTAMidTrussAir.html(formatToFixed3(m2.ota_mid_truss_degc));
    });
  }

  $('button#temp_refresh', $tempsTable).click(function() {
    refreshTemperatures();
  });

  const m2FanURL = serviceURL + '/m2/fan';
  const $fanLevelSetting = $('td.fan_set', $fanTable);
  const $fanErrMsg = $('table#M2 td.fan_err_msg');

  function refreshFan() {
    $.getJSON(m2FanURL, function(data) {
      const m2 = data.m2;
      $fanLevel.html(formatToFixed3(m2.fan_level));
      $fanRPM.html(m2.fan_rpm);
      $fanErrMsg.html('&nbsp;');
    });
  }

  $('button#fan_refresh', $fanTable).click(function() {
    refreshFan();
  });

  function setFanLevel() {
    const fanData = JSON.stringify( { m2: { fan_level: parseFloat($fanLevelSetting.html()) } } );
    $.ajax({
      url: m2FanURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: fanData,
      success: function(result) {
        refreshFan();
      },
      error: function(result) {
        $fanErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $('button#fan_set', $fanTable).click(function() {
    setFanLevel();
  });

  const setPolePositionURL = serviceURL + '/m2/pole';

  function setPolePosition() {
    const poleData = JSON.stringify( { m2: { pole: { position: parseFloat($poleMoveToPos.html()) } } } );
    $.ajax({
      url: setPolePositionURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: poleData,
      success: function(result) {
        refreshPosition();
      },
      error: function(result) {
        $poleErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $('button#pole_goto', $poleTable).click(function() {
    setPolePosition();
  });

  const setPoleLeftPositionURL = serviceURL + '/m2/pole-left';

  function setPoleLeftPosition() {
    const poleData = JSON.stringify( { m2: { pole_left: { position: parseFloat($poleLeftMoveToPos.html()) } } } );
    $.ajax({
      url: setPoleLeftPositionURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: poleData,
      success: function(result) {
        refreshPosition();
      },
      error: function(result) {
        $poleErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $('button#pole_goto', $poleLeftTable).click(function() {
    setPoleLeftPosition();
  });

  const setPoleRightPositionURL = serviceURL + '/m2/pole-right';

  function setPoleRightPosition() {
    const poleData = JSON.stringify( { m2: { pole_right: { position: parseFloat($poleRightMoveToPos.html()) } } } );
    $.ajax({
      url: setPoleRightPositionURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: poleData,
      success: function(result) {
        refreshPosition();
      },
      error: function(result) {
        $poleErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $('button#pole_goto', $poleRightTable).click(function() {
    setPoleRightPosition();
  });

  refreshStatus();

  $.getJSON(serviceURL + '/m2/config', function(data) {
    const m2 = data.m2;
    const software_limits = m2.software_limits
    const $softLimitTable = $('table#m2_cfg');
    $('td.m2_nlm', $softLimitTable).html(formatToFixed3(software_limits.negative_limit));
    $('td.m2_plm', $softLimitTable).html(formatToFixed3(software_limits.positive_limit));
    $('td.m2_mtl', $softLimitTable).html(formatToFixed3(software_limits.maximum_tilt));
    $('td.fan_volts', $fanTable).html(m2.fan_volts);
    $('td.m2_foctol', $softLimitTable).html(formatToFixed3(m2.focus_tolerance));
    const pole = m2.pole;
    $('td.pole_drv', $poleTable).html(formatToFixed2(pole.motor_drive_current));
    $('td.pole_hld', $poleTable).html(formatToFixed2(pole.motor_hold_current));
    $('td.pole_off', $poleTable).html(formatToFixed3(pole.mechanical_zero_offset));
    const pole_left = m2.pole_left;
    $('td.pole_drv', $poleLeftTable).html(formatToFixed2(pole_left.motor_drive_current));
    $('td.pole_hld', $poleLeftTable).html(formatToFixed2(pole_left.motor_hold_current));
    $('td.pole_off', $poleLeftTable).html(formatToFixed3(pole_left.mechanical_zero_offset));
    const pole_right = m2.pole_right;
    $('td.pole_drv', $poleRightTable).html(formatToFixed2(pole_right.motor_drive_current));
    $('td.pole_hld', $poleRightTable).html(formatToFixed2(pole_right.motor_hold_current));
    $('td.pole_off', $poleRightTable).html(formatToFixed3(pole_right.mechanical_zero_offset));
  });

  refreshTemperatures();
  refreshFan();
  refreshPosition();

});
