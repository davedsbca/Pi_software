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

  const backplaneURL = serviceURL + '/backplane/status';
  const $backplaneTable = $('table#bp_nfo');
  const $backplaneType = $('td.crate_type', $backplaneTable);
  const $backplaneAssembly = $('td.assembly', $backplaneTable);
  const $backplaneSize = $('td.crate_size', $backplaneTable);
  const $backplaneSisn = $('td.sisn', $backplaneTable);
  const $backplaneProgrammed = $('td.programmed', $backplaneTable);
  const $backplaneComment = $('td.comment', $backplaneTable);
  const $backplaneInlet = $('td.inlet', $backplaneTable);
  const $backplaneOutlet = $('td.outlet', $backplaneTable);
  const $backplaneFanType = $('td.fan_volts', $backplaneTable);
  const $backplaneFanLevel = $('td.fan_level', $backplaneTable);
  const $backplaneFanSpeed = $('td.fan_rpm', $backplaneTable);
  const $backplaneErrMsg = $('table#Backplane td.bp_err_msg');
  const fanLevelURL = serviceURL + '/backplane/fanlevel';
  const $fanSetLevel = $('table#Backplane td.set_fan_level');
  
  function refreshBackplane() {
    $.getJSON(backplaneURL, function(data) {
      const backplane = data.backplane;
      $backplaneType.html(backplane.type);
      $backplaneAssembly.html(backplane.assembly);
      $backplaneSize.html(backplane.size);
      $backplaneSisn.html(backplane.sisn);
      $backplaneProgrammed.html(backplane.programmed);
      $backplaneComment.html(backplane.comment);
      $backplaneInlet.html(formatToFixed2(backplane.inlet_degc) + "<b>&degC</b>");
      $backplaneOutlet.html(formatToFixed2(backplane.outlet_degc) + "<b>&degC</b>");
      $backplaneFanType.html(backplane.fan_volts + "<b>V</b>");
      $backplaneFanLevel.html(backplane.fan_level);
      $backplaneFanSpeed.html(backplane.fan_rpm + " <b>RPM</b>");
      $backplaneErrMsg.html('&nbsp;');
    });
  }

  function setFanLevel() {
    const fanLevelData = JSON.stringify( { backplane: { fanLevel: parseFloat($fanSetLevel.html()) } } );
    $.ajax({
      url: fanLevelURL,
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: fanLevelData,
      success: function(result) {
        refreshBackplane();
      },
      error: function(result) {
        $backplaneErrMsg.html(result.responseJSON.errmsg);
      }
    });
  }

  refreshBackplane();
  $('table#Backplane button#BackplaneRefresh').click(function() {
    refreshBackplane();
  });
  $('table#Backplane button#set_fan_level').click(function() {
    setFanLevel();
  });

  const slotsURL = serviceURL + '/backplane/slots';
  const $modulesDiv = $('div#Modules');
  const $emptySlotsDiv = $('div#EmptySlots');

  function refreshSlots() {
    var modulesHtml = '';
    var emptySlotsHtml = '';
    $.getJSON(slotsURL, function(data){
      const slots = data.backplane.slots;
      $.each(slots, function(idx, value){
        const slot = value.slot;
        const id = slot.id;
        if (slot.name) {
          modulesHtml +=
`
<div id="Slot${id}">
<h3 class="module" style="margin:0px"><u>Slot ${id}</u>: ${slot.name}</h3>
<table id="slot${id}_nfo" style="margin-left:20px">
    <tr><th>Assembly&nbsp;Number:<td class="assembly" style="width:48ch;text-align:left">${slot.assembly}</tr>
    <tr><th>Size:<td class="module_size" style="text-align:left">${slot.size}</tr>
    <tr><th>SiSN:<td class="sisn" style="text-align:left">${slot.sisn}</tr>
    <tr><th>Date&nbsp;Programmed:<td class="programmed" style="text-align:left">${slot.programmed}</tr>
    <tr><th style="vertical-align:top">Comment:<td class="comment" style="vertical-align:top;text-align:left">${slot.comment}</tr>
    <tr><th>Power:<td class="power" style="text-align:left">${slot.power?'ON':'OFF'}</tr>
    <tr><th>Current:<td class="current" style="text-align:left">${formatToFixed3(slot.current)}<b>A</b></tr>
    <tr><td colspan=2 style="text-align:left">
        <button class="RefreshBtn" id="RefreshSlot${id}">Refresh</button>
        <button class="PowerBtn" id="PowerSlot${id}" style="width:12ch">Power ${slot.power?'OFF':'ON'}</button>
        <a href="/backplane/slot/${id}/eeprom"><button>Download from EEPROM</button></a>
        <form action="/backplane/slot/${id}/eeprom" method="POST" enctype="multipart/form-data" style="display:inline!important;">
            <input id="upload_slot${id}_eeprom" type="file" name="file" style="display:none;" onchange="this.form.submit();"/>
            <button type="button" onclick="document.getElementById('upload_slot${id}_eeprom').click();">Upload to EEPROM</button>
        </form>
    </tr>
    <tr><td>&nbsp;</tr>
</table>
</div>
`;
        } else {
          emptySlotsHtml +=
`
<u>Slot ${$.nbspad(id, 2)}</u> <span class="PowerSlot${id}" style="display:inline-block;width:4ch">${slot.power?'ON':'OFF'}</span>
Current: <span class="CurrentSlot${id}" style="display:inline-block;width:7ch">${formatToFixed3(slot.current)}<b>A</b></span>
<button class="RefreshBtn" id="RefreshSlot${id}">Refresh</button>
<button class="PowerBtn" id="PowerSlot${id}" style="width:12ch">Power ${slot.power?'OFF':'ON'}</button>
<br>
`
        }
      });
      $modulesDiv.html(modulesHtml);
      $modulesDiv.off('click', 'button.RefreshBtn');
      $modulesDiv.on('click', 'button.RefreshBtn', function(clickEvent){
        refreshOccupiedSlot(clickEvent.currentTarget.id.replace('RefreshSlot',''));
      });
      $modulesDiv.off('click', 'button.PowerBtn');
      $modulesDiv.on('click', 'button.PowerBtn', function(clickEvent){
        const button = clickEvent.currentTarget;
        setSlotPower(button.id.replace('PowerSlot',''), button.innerText.slice(-2), refreshOccupiedSlot);
      });
      $emptySlotsDiv.html(emptySlotsHtml);
      $emptySlotsDiv.off('click', 'button.RefreshBtn');
      $emptySlotsDiv.on('click', 'button.RefreshBtn', function(clickEvent){
        refreshEmptySlot(clickEvent.currentTarget.id.replace('RefreshSlot',''));
      });
      $emptySlotsDiv.off('click', 'button.PowerBtn');
      $emptySlotsDiv.on('click', 'button.PowerBtn', function(clickEvent){
        const button = clickEvent.currentTarget;
        setSlotPower(button.id.replace('PowerSlot',''), button.innerText.slice(-2), refreshEmptySlot);
      });
    });
  }

  const slotURL = serviceURL + '/backplane/slot/';

  function refreshOccupiedSlot(slotID) {
    $.getJSON(slotURL + slotID, function(data) {
      const $slotDiv = $('div#Slot' + slotID, $modulesDiv);
      const $slotTable = $('table#slot' + slotID + '_nfo', $slotDiv);
      const slot = data.backplane.slot;
      if (slot.name) {
        $('h3.module', $slotDiv).html(`<u>Slot ${slotID}</u>: ${slot.name}`);
        $('td.assembly', $slotTable).html(slot.assembly);
        $('td.module_size', $slotTable).html(slot.size);
        $('td.sisn', $slotTable).html(slot.sisn);
        $('td.programmed', $slotTable).html(slot.programmed);
        $('td.comment', $slotTable).html(slot.comment);
        $('td.power', $slotTable).html(slot.power?'ON':'OFF');
        $('td.current', $slotTable).html(`${formatToFixed3(slot.current)}<b>A</b>`);
        $('button.PowerBtn', $slotTable).html('Power ' + (slot.power?'OFF':'ON'));
      } else {
        refreshSlots();
      }
    })
  }

  function refreshEmptySlot(slotID) {
    $.getJSON(slotURL + slotID, function(data) {
      const slot = data.backplane.slot;
      if (slot.name) {
        refreshSlots();
      } else {
        $('span.PowerSlot' + slotID, $emptySlotsDiv).html(slot.power?'ON':'OFF');
        $('span.CurrentSlot' + slotID, $emptySlotsDiv).html(`${formatToFixed3(slot.current)}<b>A</b>`);
        $('button#PowerSlot' + slotID, $emptySlotsDiv).html('Power ' + (slot.power?'OFF':'ON'));
      }
    })
  }

  function setSlotPower(slotID, power, refreshSlotFn) {
    const slotPowerData = JSON.stringify( { backplane: { slot: { id: parseInt(slotID), power: power == 'ON' } } } );
    $.ajax({
      url: slotURL + slotID + '/power',
      method: 'PUT',
      contentType: 'application/json',
      processData: false,
      data: slotPowerData,
      success: function(result) {
        refreshSlotFn(slotID);
      },
      error: function(result) {
        alert(result.responseJSON.errmsg);
      }
    });
  }

  refreshSlots();

});
