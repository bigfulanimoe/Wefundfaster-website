// Outlook Integration for WeFundFaster
// Uses Microsoft Graph API to send emails via connected Outlook account

import { Client } from '@microsoft/microsoft-graph-client';

let connectionSettings: any;

async function getAccessToken() {
  if (connectionSettings && connectionSettings.settings.expires_at && new Date(connectionSettings.settings.expires_at).getTime() > Date.now()) {
    return connectionSettings.settings.access_token;
  }
  
  const hostname = process.env.REPLIT_CONNECTORS_HOSTNAME
  const xReplitToken = process.env.REPL_IDENTITY 
    ? 'repl ' + process.env.REPL_IDENTITY 
    : process.env.WEB_REPL_RENEWAL 
    ? 'depl ' + process.env.WEB_REPL_RENEWAL 
    : null;

  if (!xReplitToken) {
    throw new Error('X_REPLIT_TOKEN not found for repl/depl');
  }

  connectionSettings = await fetch(
    'https://' + hostname + '/api/v2/connection?include_secrets=true&connector_names=outlook',
    {
      headers: {
        'Accept': 'application/json',
        'X_REPLIT_TOKEN': xReplitToken
      }
    }
  ).then(res => res.json()).then(data => data.items?.[0]);

  const accessToken = connectionSettings?.settings?.access_token || connectionSettings.settings?.oauth?.credentials?.access_token;

  if (!connectionSettings || !accessToken) {
    throw new Error('Outlook not connected');
  }
  return accessToken;
}

export async function getUncachableOutlookClient() {
  const accessToken = await getAccessToken();

  return Client.initWithMiddleware({
    authProvider: {
      getAccessToken: async () => accessToken
    }
  });
}

interface LeadData {
  propertyType: string;
  fundingType: string;
  timeline: string;
  city: string;
  state: string;
  price: string;
  name: string;
  email: string;
  phone: string;
}

function formatEmailBody(lead: LeadData): string {
  const submittedAt = new Date().toLocaleString('en-US', {
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZoneName: 'short'
  });

  return `
<!DOCTYPE html>
<html>
<head>
  <style>
    body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
    .container { max-width: 600px; margin: 0 auto; padding: 20px; }
    .header { background-color: #0B1F3B; color: white; padding: 20px; text-align: center; border-radius: 8px 8px 0 0; }
    .header h1 { margin: 0; font-size: 24px; }
    .content { background-color: #f9f9f9; padding: 20px; border: 1px solid #ddd; border-top: none; }
    .section { margin-bottom: 20px; }
    .section-title { font-size: 14px; color: #666; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 10px; border-bottom: 2px solid #1FAE5B; padding-bottom: 5px; }
    .field { margin-bottom: 12px; }
    .label { font-weight: bold; color: #0B1F3B; }
    .value { color: #333; }
    .highlight { background-color: #1FAE5B; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; }
    .footer { background-color: #0B1F3B; color: white; padding: 15px; text-align: center; font-size: 12px; border-radius: 0 0 8px 8px; }
    .timestamp { color: #999; font-size: 12px; margin-top: 20px; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>New Deal Qualification Lead</h1>
    </div>
    <div class="content">
      <div class="section">
        <div class="section-title">Contact Information</div>
        <div class="field">
          <span class="label">Name:</span> <span class="value">${lead.name || 'Not provided'}</span>
        </div>
        <div class="field">
          <span class="label">Email:</span> <span class="value">${lead.email || 'Not provided'}</span>
        </div>
        <div class="field">
          <span class="label">Phone:</span> <span class="value">${lead.phone || 'Not provided'}</span>
        </div>
      </div>
      
      <div class="section">
        <div class="section-title">Deal Details</div>
        <div class="field">
          <span class="label">Property Type:</span> <span class="highlight">${lead.propertyType || 'Not specified'}</span>
        </div>
        <div class="field">
          <span class="label">Funding Type:</span> <span class="highlight">${lead.fundingType || 'Not specified'}</span>
        </div>
        <div class="field">
          <span class="label">Location:</span> <span class="value">${lead.city || 'Not provided'}${lead.city && lead.state ? ', ' : ''}${lead.state || ''}</span>
        </div>
        <div class="field">
          <span class="label">Approximate Value:</span> <span class="value">${lead.price || 'Not provided'}</span>
        </div>
        <div class="field">
          <span class="label">Timeline:</span> <span class="value">${lead.timeline || 'Not specified'}</span>
        </div>
      </div>
      
      <div class="timestamp">
        Submitted: ${submittedAt}
      </div>
    </div>
    <div class="footer">
      WeFundFaster.com - Where Real Estate Investors Go to Get Funded Fast
    </div>
  </div>
</body>
</html>
  `.trim();
}

export async function sendLeadEmail(lead: LeadData): Promise<void> {
  const client = await getUncachableOutlookClient();
  
  const message = {
    subject: `New Lead: ${lead.fundingType} - ${lead.propertyType} in ${lead.city}, ${lead.state}`,
    body: {
      contentType: 'HTML',
      content: formatEmailBody(lead)
    },
    toRecipients: [
      {
        emailAddress: {
          address: 'acquisitions@wefundfaster.com'
        }
      }
    ]
  };

  await client.api('/me/sendMail').post({ message });
}
