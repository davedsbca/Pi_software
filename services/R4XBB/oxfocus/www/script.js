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

  function formatFocus(value) {
    return (Math.round(value * 1000) / 1000).toFixed(3);
  };

  function updateFocus(focus) {
    const $table = $('table#focus_nfo');
    $('td.focus_pos', $table).html(formatFocus(focus.position));
    $('td.focus_hom', $table).html(focus.homing.toString());
    $('td.focus_mov', $table).html(focus.moving.toString());
    $('td.focus_nlm', $table).html(focus.negative_limit.toString());
    $('td.focus_plm', $table).html(focus.positive_limit.toString());
  }

  function refreshFocus() {
    $.getJSON(serviceURL + '/focus', function(data) {
      updateFocus(data.focus);
      $('table#Focus td.focus_err_msg').html('&nbsp;');
    });
  };

  function pollFocus() {
    $.getJSON(serviceURL + '/focus', function(data) {
      const focus = data.focus;
      updateFocus(focus);
      if (focus.homing || focus.moving) {
        setTimeout(pollFocus, 1000);
      }
    });
  };

  function homeFocus() {
    const body = {
      focus: {
        homing: true
      }
    };
    $.ajax({
      url: serviceURL + '/focus/homing',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        setTimeout(pollFocus, 1000);
      },
      error: function(result) {
        $('table#Focus td.focus_err_msg').html(result.responseJSON.errmsg);
      }
    });
  };

  function moveFocus() {
    const body = {
      focus: {
        position: parseFloat($('td.focus_goto', $('table#focus_nfo')).html())
      }
    };
    $.ajax({
      url: serviceURL + '/focus/position',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: JSON.stringify(body),
      success: function(result) {
        setTimeout(pollFocus, 1000);
      },
      error: function(result) {
        $('table#Focus td.focus_err_msg').html(result.responseJSON.errmsg);
      }
    });
  };

  const focusCfgURL = serviceURL + '/focus/config'
  $.getJSON(focusCfgURL, function(data) {
    const $table = $('table#focus_nfo');
    const focus = data.focus;
    $('td.focus_mzo', $table).html(formatFocus(focus.mechanical_zero_offset));
    $('td.focus_enc', $table).html(focus.encoder_disabled.toString());
  });
  refreshFocus();
  $('table#focus_nfo button#focus_refresh').click(function() {
    refreshFocus();
  });
  $('table#focus_nfo button#focus_home').click(function() {
    homeFocus();
  });
  $('table#focus_nfo button#focus_goto').click(function() {
    moveFocus();
  });

  function formatEnv(value) {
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
    $(tdtag + '_temp', $table).html(formatEnv(fwdata.environment.temperature));
    $(tdtag + '_hum', $table).html(formatEnv(fwdata.environment.humidity));
    $(tdtag + '_pos', $table).html(formatPosition(fwdata.position));
  };

  function refreshFilterwheel(fwid) {
    $.getJSON(serviceURL + '/filterwheel/' + fwid, function(data) {
      updateFilterwheelStats(fwid, data.filterwheel);
      $('table#Filterwheel td.fw_err_msg').html('&nbsp;');
    });
  };

  function pollFilterwheel(fwid) {
    $.getJSON(serviceURL + '/filterwheel/' + fwid, function(data) {
      const filterwheel = data.filterwheel;
      updateFilterwheelStats(fwid, filterwheel);
      if (filterwheel.position === 808) {
        setTimeout(pollFilterwheel, 1000, fwid);
      }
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
        setTimeout(pollFilterwheel, 1000, fwid);
      },
      error: function(result) {
        $('table#Filterwheel td.fw_err_msg').html(result.responseJSON.errmsg);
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
        setTimeout(pollFilterwheel, 1000, fwid);
      },
      error: function(result) {
        $('table#Filterwheel td.fw_err_msg').html(result.responseJSON.errmsg);
      }
    });
  };

  const filterwheelURL = serviceURL + '/filterwheels';
  $.getJSON(filterwheelURL, function(data) {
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

});
