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

  const filterwheelURL = serviceURL + '/filterwheel/0';
  const filterwheelHomeURL = filterwheelURL + '/homing';
  const filterwheelHomeData = JSON.stringify( { filterwheel: { id: 0, homing: true } } );
  const filterwheelMoveURL = filterwheelURL + '/position';
  const $filterwheelTable = $('table#fw_0');
  const $filterwheelTemperature = $('td.fw_0_temp', $filterwheelTable);
  const $filterwheelHumidity = $('td.fw_0_hum', $filterwheelTable);
  const $filterwheelPosition = $('td.fw_0_pos', $filterwheelTable);
  const $filterwheelRefreshBtn = $('button#fw_0_refresh', $filterwheelTable);
  const $filterwheelMoveToPos = $('td.fw_0_move', $filterwheelTable);
  const $filterwheelErrMsg = $('table#Filterwheel td.fw_err_msg');

  function formatPosition(value) {
    var result = value;
    if (value === -1) {
      result = 'unknown';
    } else if (value === 808) {
      result = 'changing';
    }
    return result;
  }

  function updateFilterwheelStats(filterwheel) {
    $filterwheelTemperature.html(formatToFixed2(filterwheel.environment.temperature));
    $filterwheelHumidity.html(formatToFixed2(filterwheel.environment.humidity));
    $filterwheelPosition.html(formatPosition(filterwheel.position));
  }

  function pollFilterwheel() {
    $.getJSON(filterwheelURL, function(data) {
      const filterwheel = data.filterwheel;
      updateFilterwheelStats(filterwheel);
      if (filterwheel.position === 808) {
        setTimeout(pollFilterwheel, 1000);
      } else {
        $filterwheelErrMsg.html('&nbsp;');
        $filterwheelRefreshBtn.prop('disabled', false);
      }
    });
  }

  function refreshFilterwheel() {
    $filterwheelRefreshBtn.prop('disabled', true);
    pollFilterwheel();
  }

  function homeFilterwheel() {
    $.ajax({
      url: filterwheelHomeURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: filterwheelHomeData,
      success: function(result) {
        refreshFilterwheel();
      },
      error: function(result) {
        $filterwheelErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  function moveFilterwheel() {
    const filterwheelMoveData = JSON.stringify( { filterwheel: { id: 0, position: parseInt($filterwheelMoveToPos.html()) } } );
    $.ajax({
      url: filterwheelMoveURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: filterwheelMoveData,
      success: function(result) {
        refreshFilterwheel();
      },
      error: function(result) {
        $filterwheelErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $.getJSON(filterwheelURL + '/config', function(data) {
    $('td.fw_0_drv', $filterwheelTable).html(formatToFixed2(data.filterwheel.motor_drive_current));
  });
  $.getJSON(filterwheelURL, function(data) {
    const filterwheel = data.filterwheel;
    $('td.fw_0_type', $filterwheelTable).html($.nbspad(filterwheel.type.positions, 8));
    updateFilterwheelStats(filterwheel);
    if (filterwheel.position === 808) {
      $filterwheelRefreshBtn.prop('disabled', true);
      setTimeout(pollFilterwheel, 1000);
    }
    $('button#fw_0_refresh', $filterwheelTable).click(function() {
      refreshFilterwheel();
    });
    $('button#fw_0_home', $filterwheelTable).click(function() {
      homeFilterwheel();
    });
    $('button#fw_0_move', $filterwheelTable).click(function() {
      moveFilterwheel();
    });
  });

});
