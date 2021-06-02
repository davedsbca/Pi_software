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

  function updateFanStats(fanid, fandata) {
    const $table = $('table#fan_' + fanid)
    const tdtag = 'td.fan_' + fanid;
    $(tdtag + '_state', $table).html(fandata.settings.enabled ? 'enabled' : 'disabled');
    $(tdtag + '_rpm', $table).html(fandata.rpm);
    $('button#fan_' + fanid + '_toggle', $table).html(fandata.settings.enabled ? 'Disable Fan' : 'Enable Fan');
    const speed = (fandata.settings.speed_percent === 0) ? fan_speed_cache[fanid] : fandata.settings.speed_percent;
    $(tdtag + '_speed', $table).html(speed);
  };

  function refreshFan(fanid) {
    $.getJSON(serviceURL + '/fan/' + fanid, function(data) {
      updateFanStats(fanid, data.fan);
      $('table#Fans td.fan_err_msg').html('&nbsp;');
    });
  };

  function changeFanSettings(fanid, enable, speed) {
    const body = {
      fan: {
        id: fanid,
        settings: {
          enabled: enable,
          speed_percent: speed
        }
      }
    };
    $.ajax({
      url: serviceURL + '/fan/' + fanid + '/settings',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        fan_speed_cache[fanid] = speed;
        refreshFan(fanid);
      },
      error: function(result) {
        $('table#Fans td.fan_err_msg').html(result.responseJSON.errmsg);
      }
    });
  };

  const fanURL = serviceURL + '/fans';
  $.getJSON(fanURL, function(data) {
    data.fans.forEach(function(object, idx) {
      const $table = $('table#fan_' + idx)
      const fan = object.fan;
      var fantype = fan.type.vdc + 'V ' + fan.type.pins + '-pin';
      if (fan.type.speed_ctrl === 'pwm') {
        fantype += ' PWM';
      }
      $('td.fan_' + idx + '_type', $table).html($.nbspad(fantype, 13));
      updateFanStats(idx, fan);
      if (fan.type.speed_ctrl === 'none') {
        $('table#fan_' + idx + ' tr:last').remove()
      }
      $('button#fan_' + idx + '_refresh', $table).click(function() {
        refreshFan(idx);
      });
      $('button#fan_' + idx + '_toggle', $table).click(function() {
        const $table = $('table#fan_' + idx)
        const enable = $('button#fan_' + idx + '_toggle', $table).html() === 'Enable Fan';
        const speed = parseInt($('td.fan_' + idx + '_speed', $table).html());
        changeFanSettings(idx, enable, speed);
      });
      $('button#fan_' + idx + '_setspeed', $table).click(function() {
        const $table = $('table#fan_' + idx)
        const enable = $('button#fan_' + idx + '_toggle', $table).html() === 'Disable Fan';
        const speed = parseInt($('td.fan_' + idx + '_speed', $table).html());
        changeFanSettings(idx, enable, speed);
      });
    });
  });

  const heaterURL = serviceURL + '/heater/power';

  function refreshHeater() {
    $.getJSON(heaterURL, function(data) {
      $('table#heater_0 td.htr_power').html(data.heater.power_percent);
      $('table#Heater td.htr_err_msg').html('&nbsp;');
    });
  };

  function setHeaterPower() {
    const body = {
      heater: {
        power_percent: parseInt($('td.htr_setting', $('table#heater_0')).html())
      }
    };
    $.ajax({
      url: heaterURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        refreshHeater();
      },
      error: function(result) {
        $('table#Heater td.htr_err_msg').html(result.responseJSON.errmsg);
      }
    });
  };

  $.getJSON(heaterURL, function(data) {
    const $table = $('table#heater_0');
    $('td.htr_power', $table).html(data.heater.power_percent);
    $('button#htr_refresh', $table).click(function() {
      refreshHeater();
    });
    $('button#htr_setpower', $table).click(function() {
      setHeaterPower();
    });
  });

  const statusURL = serviceURL + '/status'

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
    });
  }

  refreshStatus();
  $('table#Status button#StatusRefresh').click(function() {
    refreshStatus();
  });

});
