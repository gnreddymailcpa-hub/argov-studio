const providers={
 gmail:['Gmail','gmail.readonly','gmail.compose','Google OAuth access token'],
 calendar:['Google Calendar','calendar.events.readonly','calendar.events','Google OAuth access token'],
 drive:['Google Drive','drive.metadata.readonly','','Google OAuth access token'],
 sheets:['Google Sheets','spreadsheets.readonly','spreadsheets','Google OAuth access token'],
 slack:['Slack','channels:read','chat:write','Slack bot token'],
 whatsapp:['WhatsApp Business','whatsapp_business_management','whatsapp_business_messaging','Meta access token']
}
const operations={
 mail:['gmail','Find message IDs',{query:'is:unread'}],
 draft:['gmail','Create draft',{to:'recipient@example.com',subject:'Follow-up',text:'Draft text'},true],
 events:['calendar','List upcoming events',{}],
 event:['calendar','Create calendar event',{title:'Meeting',start:'2030-01-02T09:00:00Z',end:'2030-01-02T09:30:00Z'},true],
 files:['drive','List recent files',{}],
 cells:['sheets','Read cells',{spreadsheetId:'YOUR_SHEET_ID',range:'Sheet1!A1:C10'}],
 append:['sheets','Append row',{spreadsheetId:'YOUR_SHEET_ID',range:'Sheet1!A:C',values:['Example','Row']},true],
 channels:['slack','List public channels',{}],
 post:['slack','Post channel message',{channel:'CHANNEL_ID',text:'Message'},true],
 number:['whatsapp','Read business number',{}],
 send:['whatsapp','Send text in an active service window',{to:'INTERNATIONAL_DIGITS',text:'Message'},true]
}
function providerLabel(op){return providers[operations[op][0]][0]+' · '+operations[op][1]}
