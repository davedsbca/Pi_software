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

$(document).ready(function() {

  const serviceURL = 'http://' + window.location.hostname;
  $('table.editable').editableTableWidget();

  var fan_speed_cache = [100, 100, 100];

  function formatFloat(value) {
    return (Math.round(value * 100) / 100).toFixed(2);
  };

  function formatPosition(value) {
    var result = value;
    if (value === -1) {
      result = 'unknown';
    } else if (value === 808) {
      result = 'changing';
    }
    return result;
  };

  function updateFilterwheelStats(fwid, fwdata) {
    const $table = $('table#fw_' + fwid)
    const tdtag = 'td.fw_' + fwid;
    $(tdtag + '_temp', $table).html(formatFloat(fwdata.environment.temperature));
    $(tdtag + '_hum', $table).html(formatFloat(fwdata.environment.humidity));
    $(tdtag + '_pos', $table).html(formatPosition(fwdata.position));
  };

  function refreshFilterwheel(fwid) {
    $.getJSON(serviceURL + '/filterwheel/' + fwid, function(data) {
      updateFilterwheelStats(fwid, data.filterwheel);
      $('table#Filterwheels td.fw_err_msg').html('&nbsp;');
    });
  };

  function homeFilterwheel(fwid) {
    const body = {
      filterwheel: {
        id: fwid,
        homing: true
      }
    };
    $.ajax({
      url: serviceURL + '/filterwheel/' + fwid + '/homing',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        refreshFilterwheel(fwid);
      },
      error: function(result) {
        $('table#Filterwheels td.fw_err_msg').html(result.responseJSON.errmsg);
      }
    });
  };

  function moveFilterwheel(fwid) {
    const body = {
      filterwheel: {
        id: fwid,
        position: parseInt($('td.fw_' + fwid + '_move', $('table#fw_' + fwid)).html())
      }
    };
    $.ajax({
      url: serviceURL + '/filterwheel/' + fwid + '/position',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        refreshFilterwheel(fwid);
      },
      error: function(result) {
        $('table#Filterwheels td.fw_err_msg').html(result.responseJSON.errmsg);
      }
    });
  };

  const filterwheelURL = serviceURL + '/filterwheels';
  $.getJSON(filterwheelURL, function(data) {
    if (data.filterwheels.length === 1) {
      $('table#Filterwheels tr:first')[0].deleteCell(-1);
      $('table#Filterwheels tr:eq(2)').remove();
    }
    data.filterwheels.forEach(function(object, idx) {
      const $table = $('table#fw_' + idx);
      $('td.fw_' + idx + '_type', $table).html($.nbspad(object.filterwheel.type.positions, 8));
      updateFilterwheelStats(idx, object.filterwheel);
      $('button#fw_' + idx + '_refresh', $table).click(function() {
        refreshFilterwheel(idx);
      });
      $('button#fw_' + idx + '_home', $table).click(function() {
        homeFilterwheel(idx);
      });
      $('button#fw_' + idx + '_move', $table).click(function() {
        moveFilterwheel(idx);
      });
    });
  });

  const statusURL = serviceURL + '/status';

  function refreshStatus() {
    $.getJSON(statusURL, function(data) {
      const $table = $('table#Status');
      $('td.sw_version', $table).html(data.software);
      $('td.fw_version', $table).html(data.firmware);
      $('td.time', $table).html(data.time);
      $('td.uptime', $table).html(data.uptime);
      $('td.mem_total', $table).html(data.mem_total);
      $('td.mem_free', $table).html(data.mem_free);
      $('td.mem_available', $table).html(data.mem_avail);
      $('td.swap_total', $table).html(data.swap_total);
      $('td.swap_free', $table).html(data.swap_free);
      $('td.loadavg_1min', $table).html(data.load_avg_1m);
      $('td.loadavg_5min', $table).html(data.load_avg_5m);
      $('td.loadavg_15min', $table).html(data.load_avg_15m);
      $('td.cpu_temp', $table).html(data.cpu_temp);
    });
  }

  refreshStatus();
  $('table#Status button#StatusRefresh').click(function() {
    refreshStatus();
  });

  const sensorURL = serviceURL + '/filterwheels/sensors';
  const sensorKey = 'DT EV OD P8 P4 P2 P1 POS STAT\n';

  function updateSensors() {
    $.getJSON(sensorURL, function(data) {
      data.filterwheels.forEach(function(object, idx) {
        const $table = $('table#fw_' + idx);
        $('pre#fw_' + idx + '_sens', $table).html(sensorKey + object.filterwheel.sensors);
      });
    });
  }

  setInterval(updateSensors, 100);

});
