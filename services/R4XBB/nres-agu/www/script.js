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

  const aguwheelURL = serviceURL + '/aguwheel';
  const aguwheelHomeURL = aguwheelURL + '/homing';
  const aguwheelHomeData = JSON.stringify( { aguwheel: { homing: true } } );
  const aguwheelMoveURL = aguwheelURL + '/position';
  const $aguwheelTable = $('table#aguw');
  const $aguwheelPosition = $('td.aguw_pos', $aguwheelTable);
  const $aguwheelRefreshBtn = $('button#aguw_refresh', $aguwheelTable);
  const $aguwheelMoveToPos = $('td.aguw_move', $aguwheelTable);
  const $aguwheelErrMsg = $('table#AGUwheel td.agu_err_msg');

  function formatPosition(value) {
    var result = value;
    if (value === -1) {
      result = 'unknown';
    } else if (value === 808) {
      result = 'changing';
    }
    return result;
  }

  function updateAGUwheelStats(aguwheel) {
    $aguwheelPosition.html(formatPosition(aguwheel.position));
  }

  function pollAGUwheel() {
    $.getJSON(aguwheelURL, function(data) {
      const aguwheel = data.aguwheel;
      updateAGUwheelStats(aguwheel);
      if (aguwheel.position === 808) {
        setTimeout(pollAGUwheel, 1000);
      } else {
        $aguwheelErrMsg.html('&nbsp;');
        $aguwheelRefreshBtn.prop('disabled', false);
      }
    });
  }

  function refreshAGUwheel() {
    $aguwheelRefreshBtn.prop('disabled', true);
    pollAGUwheel();
  }

  function homeAGUwheel() {
    $.ajax({
      url: aguwheelHomeURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: aguwheelHomeData,
      success: function(result) {
        refreshAGUwheel();
      },
      error: function(result) {
        $aguwheelErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  function moveAGUwheel() {
    const aguwheelMoveData = JSON.stringify( { aguwheel: { position: parseInt($aguwheelMoveToPos.html()) } } );
    $.ajax({
      url: aguwheelMoveURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: aguwheelMoveData,
      success: function(result) {
        refreshAGUwheel();
      },
      error: function(result) {
        $aguwheelErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  $.getJSON(aguwheelURL + '/config', function(data) {
    $('td.aguw_type', $aguwheelTable).html($.nbspad(data.aguwheel.positions, 8));
    $('td.aguw_drv', $aguwheelTable).html(formatToFixed2(data.aguwheel.motor_drive_current));
    $('td.aguw_ids', $aguwheelTable).html(data.aguwheel.ignore_detent_sensor.toString());
  });
  $.getJSON(aguwheelURL, function(data) {
    const aguwheel = data.aguwheel;
    updateAGUwheelStats(aguwheel);
    if (aguwheel.position === 808) {
      $aguwheelRefreshBtn.prop('disabled', true);
      setTimeout(pollAGUwheel, 1000);
    }
    $('button#aguw_refresh', $aguwheelTable).click(function() {
      refreshAGUwheel();
    });
    $('button#aguw_home', $aguwheelTable).click(function() {
      homeAGUwheel();
    });
    $('button#aguw_move', $aguwheelTable).click(function() {
      moveAGUwheel();
    });
  });

});
