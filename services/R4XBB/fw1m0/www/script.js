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

function formatToFixed6(value) {
  return (Math.round(value * 1000000) / 1000000).toFixed(6);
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

  refreshStatus();
  $('button#StatusRefresh', $statusTable).click(function() {
    refreshStatus();
  });

  const envURL = serviceURL + '/filterwheel/0/environment';
  const $envTable = $('table#fw_env');
  const $filterwheelTemperature = $('td.fw_tmp', $envTable);
  const $filterwheelHumidity = $('td.fw_hum', $envTable);

  function refreshEnvironment() {
    $.getJSON(envURL, function(data) {
      const enviroment = data.filterwheel.environment;
      $filterwheelTemperature.html(formatToFixed2(enviroment.temperature));
      $filterwheelHumidity.html(formatToFixed2(enviroment.humidity));
    });
  }

  refreshEnvironment();
  $('button#EnvRefresh', $envTable).click(function() {
    refreshEnvironment();
  });

  const filterwheelsURL = serviceURL + '/filterwheels/';

  $.getJSON(filterwheelsURL + 'config', function(data) {
    data.filterwheels.forEach(function(object, idx) {
      if (object.filterwheel.disabled) {
        $('td.fw_' + idx + '_disabled', $('table#fw_' + idx)).html('*DISABLED*');
      }
    });
  });

  const filterwheelURL = serviceURL + '/filterwheel/';
  const $filterwheelTable = $('table#Filterwheels');
  const $filterwheelRefreshBtn = $('button#fw_refresh', $filterwheelTable);
  const $filterwheelHomeBtn = $('button#fw_homeall', $filterwheelTable);
  const $filterwheelMoveBtn = $('button#fw_moveall', $filterwheelTable);
  const $filterwheelErrMsg = $('td.fw_err_msg', $filterwheelTable);

  function updateFilterwheelPosition(fwid, position) {
    var value = position;
    if (position === -1) {
      value = 'unknown';
    } else if (position === 808) {
      value = 'changing';
    }
    $('td.fw_' + fwid + '_pos', $('table#fw_' + fwid)).html(value);
  }

  function pollFilterwheels() {
    var keepPolling = false;
    $.getJSON(filterwheelsURL + 'position', function(data) {
      data.filterwheels.forEach(function(object, idx) {
        const position = object.filterwheel.position;
        updateFilterwheelPosition(idx, position);
        if (position === 808) {
          keepPolling = true;
        }
      });
      if (keepPolling) {
        setTimeout(pollFilterwheels, 1000);
      } else {
        $filterwheelErrMsg.html('&nbsp;');
        $filterwheelRefreshBtn.prop('disabled', false);
      }
    });
  }

  function refreshFilterwheels() {
    $filterwheelRefreshBtn.prop('disabled', true);
    pollFilterwheels();
  }

  function homeFilterwheel(fwid) {
    const body = {
      filterwheel: {
        id: fwid,
        homing: true
      }
    };
    $.ajax({
      url: filterwheelURL + fwid + '/homing',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        refreshFilterwheels();
      },
      error: function(result) {
        $filterwheelErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  function moveFilterwheel(fwid) {
    const body = {
      filterwheel: {
        id: fwid,
        position: parseInt($('td.fw_' + fwid + '_move', $('table#fw_' + fwid)).html())
      }
    };
    $.ajax({
      url: filterwheelURL + fwid + '/position',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        refreshFilterwheels();
      },
      error: function(result) {
        $filterwheelErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  function homeFilterwheels() {
    const body = {
      filterwheels: [
        {filterwheel: {
          id: 0,
          homing: true
        }},
        {filterwheel: {
          id: 1,
          homing: true
        }},
        {filterwheel: {
          id: 2,
          homing: true
        }},
      ]
    };
    $.ajax({
      url: filterwheelsURL + 'homing',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        refreshFilterwheels();
      },
      error: function(result) {
        $filterwheelErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  function moveFilterwheels() {
    const body = {
      filterwheels: [
        {filterwheel: {
          id: 0,
          position: parseInt($('td.fw_0_move', $('table#fw_0')).html())
        }},
        {filterwheel: {
          id: 1,
          position: parseInt($('td.fw_1_move', $('table#fw_1')).html())
        }},
        {filterwheel: {
          id: 2,
          position: parseInt($('td.fw_2_move', $('table#fw_2')).html())
        }},
      ]
    };
    $.ajax({
      url: filterwheelsURL + 'position',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        refreshFilterwheels();
      },
      error: function(result) {
        $filterwheelErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $.getJSON(filterwheelsURL + 'position', function(data) {
    var wheelMoving = false;
    data.filterwheels.forEach(function(object, idx) {
      const position = object.filterwheel.position;
      updateFilterwheelPosition(idx, position);
      if (position === 808) {
        wheelMoving = true;
      }
      const $table = $('table#fw_' + idx);
      $('button#fw_' + idx + '_home', $table).click(function() {
        homeFilterwheel(idx);
      });
      $('button#fw_' + idx + '_move', $table).click(function() {
        moveFilterwheel(idx);
      });
    });
    if (wheelMoving === true) {
      $filterwheelRefreshBtn.prop('disabled', true);
      setTimeout(pollFilterwheels, 1000);
    }
    $filterwheelRefreshBtn.click(function() {
      refreshFilterwheels();
    });
    $filterwheelHomeBtn.click(function() {
      homeFilterwheels();
    });
    $filterwheelMoveBtn.click(function() {
      moveFilterwheels();
    });
  });

  const shutterURL = serviceURL + '/shutter';
  const $shutterTable = $('table#Shutter');
  const $shutterCfgTable = $('table#shutter_cfg', $shutterTable);
  const $shutterOpenPosition = $('td.sh_pos_open', $shutterCfgTable);
  const $shutterClose1Position = $('td.sh_pos_close1', $shutterCfgTable);
  const $shutterClose2Position = $('td.sh_pos_close2', $shutterCfgTable);

  $.getJSON(shutterURL + '/config', function(data) {
    const shutter = data.shutter;
    $('td.sh_mzo', $shutterCfgTable).html(formatToFixed3(shutter.mechanical_zero_offset));
    $shutterOpenPosition.html(formatToFixed3(shutter.open_position));
    $shutterClose1Position.html(formatToFixed3(shutter.close_1_position));
    $shutterClose2Position.html(formatToFixed3(shutter.close_2_position));
  });

  const shutterExposureURL = shutterURL + '/exposure';
  const $exposureInfoTable = $('table#expose_nfo', $shutterTable);
  const $exposureDuration = $('td.ex_duration', $exposureInfoTable);
  const $exposureLight = $('td.ex_light', $exposureInfoTable);
  const $exposureUTStart = $('td.ex_utstart', $exposureInfoTable);
  const $exposureUTStop = $('td.ex_utstop', $exposureInfoTable);
  const $exposureClkErr = $('td.ex_clkerr', $exposureInfoTable);

  function refreshExposure() {
    $.getJSON(shutterExposureURL, function(data) {
      const exposure = data.shutter.exposure;
      $exposureDuration.html(formatToFixed3(exposure.duration));
      $exposureLight.html(exposure.light.toString());
      $exposureUTStart.html(formatToFixed6(exposure.utstart));
      $exposureUTStop.html(formatToFixed6(exposure.utstop));
      $exposureClkErr.html(formatToFixed6(exposure.clock_error));
      });
  }

  const $shutterCtlTable = $('table#shutter_ctl', $shutterTable);
  const $shutterExposing = $('td.sh_exposing', $shutterCtlTable);
  const $shutterHoming = $('td.sh_homing', $shutterCtlTable);
  const $shutterMoving = $('td.sh_moving', $shutterCtlTable);
  const $shutterOpen = $('td.sh_open', $shutterCtlTable);
  const $shutterPosition = $('td.sh_pos', $shutterCtlTable);
  const $shutterRefreshBtn = $('button#sh_refresh', $shutterCtlTable);
  const $shutterErrMsg = $('td.sh_errmsg', $shutterTable);
  var pollingShutter = false;

  function updateShutter(shutter) {
    $shutterExposing.html(shutter.exposing.toString());
    $shutterHoming.html(shutter.homing.toString());
    $shutterMoving.html(shutter.moving.toString());
    $shutterOpen.html(shutter.open.toString());
    $shutterPosition.html(formatToFixed3(shutter.position));
  }

  function pollShutter() {
    $.getJSON(shutterURL, function(data) {
      const shutter = data.shutter;
      updateShutter(shutter);
      if (shutter.exposing && !pollingShutter) {
        setTimeout(refreshExposure, 250);
      }
      if (shutter.exposing || shutter.homing || shutter.moving) {
        pollingShutter = true;
        setTimeout(pollShutter, 1000);
      } else {
        pollingShutter = false;
        setTimeout(refreshExposure, 250);
        $shutterErrMsg.html('&nbsp;');
        $shutterRefreshBtn.prop('disabled', false);
      }
    });
  }

  function refreshShutter() {
    $shutterRefreshBtn.prop('disabled', true);
    pollShutter();
  }

  const shutterHomeURL = shutterURL + '/homing';
  const shutterHomeData = JSON.stringify( { shutter: { homing: true } } );

  function homeShutter() {
    $.ajax({
      url: shutterHomeURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: shutterHomeData,
      success: function(result) {
        refreshShutter();
      },
      error: function(result) {
        $shutterErrMsg.html(result.responseJSON.errmsg);
      }
    });    
  }

  const shutterMoveURL = shutterURL + '/position';
  const $shutterMoveToPos = $('td.sh_move', $shutterCtlTable);
  var shutterMoveDict = { shutter: { position: 0.0 } };

  function moveShutter(position) { 
    shutterMoveDict.shutter.position = position;
    const shutterMoveData = JSON.stringify(shutterMoveDict);
    $.ajax({
      url: shutterMoveURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: shutterMoveData,
      success: function(result) {
        refreshShutter();
      },
      error: function(result) {
        $shutterErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  refreshShutter();
  $shutterRefreshBtn.click(function() {
    refreshShutter();
  });
  $('button#sh_home', $shutterCtlTable).click(function() {
    homeShutter();
  });
  $('button#sh_open', $shutterCtlTable).click(function() {
    moveShutter(parseFloat($shutterOpenPosition.html()));
  });
  $('button#sh_close1', $shutterCtlTable).click(function() {
    moveShutter(parseFloat($shutterClose1Position.html()));
  });
  $('button#sh_close2', $shutterCtlTable).click(function() {
    moveShutter(parseFloat($shutterClose2Position.html()));
  });
  $('button#sh_move', $shutterCtlTable).click(function() {
    moveShutter(parseFloat($shutterMoveToPos.html()));
  });

  const $exposeDuration = $('td.ex_exposedur', $shutterCtlTable);
  const $exposeLight = $('select#ex_light', $shutterCtlTable);
  var exposeDict = { shutter: { exposure: { duration: 0.0, light: true } } };

  function startExposure() {
    exposeDict.shutter.exposure.duration = parseFloat($exposeDuration.html());
    exposeDict.shutter.exposure.light = $exposeLight.val() === "true";
    const exposeData = JSON.stringify(exposeDict);
    $.ajax({
      url: shutterExposureURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: exposeData,
      success: function(result) {
        refreshShutter();
      },
      error: function(result) {
        $shutterErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  const stopExposureURL = shutterURL + '/exposing';
  const stopExposureData = JSON.stringify( { shutter: { exposing: false } } );

  function stopExposure() {
    $.ajax({
      url: stopExposureURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: stopExposureData,
      success: function(result) {
        refreshShutter();
      },
      error: function(result) {
        $shutterErrMsg.html(result.responseJSON.errmsg);
      }
    });    
  }

  $('button#ex_expose', $shutterCtlTable).click(function() {
    startExposure();
  });
  $('button#ex_stop', $shutterCtlTable).click(function() {
    stopExposure();
  });

});
