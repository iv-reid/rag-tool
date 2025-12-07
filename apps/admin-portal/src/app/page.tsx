'use client';

import { Card, CardHeader, CardTitle, CardContent, Button, Input, Badge } from '@agency-os/design-system';
import { useState } from 'react';

export default function AdminDashboard() {
  const [activeView, setActiveView] = useState('dashboard');
  const [aiQuestion, setAiQuestion] = useState('');
  const [aiResponse, setAiResponse] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const stats = [
    { label: 'Active Projects', value: '12', change: '+2' },
    { label: 'Open Proposals', value: '8', change: '+3' },
    { label: 'Revenue (MTD)', value: '245K', change: '+12%' },
    { label: 'Team Utilization', value: '87%', change: '-3%' },
  ];

  const recentProjects = [
    { id: 1, name: 'E-commerce Platform', client: 'Acme Corp', status: 'in_progress', health: 'green' },
    { id: 2, name: 'Mobile App', client: 'TechStart', status: 'in_progress', health: 'yellow' },
    { id: 3, name: 'Website Redesign', client: 'RetailCo', status: 'planning', health: 'green' },
  ];

  const handleAskAI = async () => {
    if (!aiQuestion.trim()) return;
    
    setIsLoading(true);
    try {
      // Simulate API call - in production, this would call RAG service
      await new Promise(resolve => setTimeout(resolve, 2000));
      setAiResponse('Based on recent projects, the average project duration is 12 weeks with a 92% on-time delivery rate. Key success factors include early stakeholder alignment and bi-weekly check-ins.');
    } catch (error) {
      setAiResponse('Error: Unable to get AI response');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Sidebar */}
      <div className="fixed inset-y-0 left-0 w-64 bg-white border-r border-gray-200">
        <div className="p-6">
          <h1 className="text-xl font-bold text-gray-900">Agency OS Admin</h1>
        </div>
        <nav className="px-4 space-y-1">
          {[
            { id: 'dashboard', label: 'Dashboard' },
            { id: 'projects', label: 'Projects' },
            { id: 'proposals', label: 'Proposals' },
            { id: 'ai-assistant', label: 'AI Assistant' },
            { id: 'analytics', label: 'Analytics' },
          ].map((item) => (
            <button
              key={item.id}
              onClick={() => setActiveView(item.id)}
              className={'w-full text-left px-4 py-2 rounded-lg text-sm font-medium ' + (
                activeView === item.id
                  ? 'bg-blue-50 text-blue-700'
                  : 'text-gray-700 hover:bg-gray-50'
              )}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Main Content */}
      <div className="ml-64 p-8">
        {activeView === 'dashboard' && (
          <div className="space-y-8">
            <div>
              <h2 className="text-2xl font-bold text-gray-900 mb-6">Dashboard</h2>
              
              {/* Stats Grid */}
              <div className="grid grid-cols-4 gap-6 mb-8">
                {stats.map((stat) => (
                  <Card key={stat.label}>
                    <CardContent>
                      <p className="text-sm text-gray-600">{stat.label}</p>
                      <div className="flex items-baseline justify-between mt-2">
                        <p className="text-3xl font-semibold text-gray-900">{stat.value}</p>
                        <span className={'text-sm font-medium ' + (stat.change.startsWith('+') ? 'text-green-600' : 'text-red-600')}>
                          {stat.change}
                        </span>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>

              {/* Recent Projects */}
              <Card>
                <CardHeader>
                  <CardTitle>Recent Projects</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3">
                    {recentProjects.map((project) => (
                      <div key={project.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                        <div>
                          <p className="font-medium text-gray-900">{project.name}</p>
                          <p className="text-sm text-gray-600">{project.client}</p>
                        </div>
                        <div className="flex items-center gap-3">
                          <Badge variant={project.health === 'green' ? 'success' : 'warning'}>
                            {project.status}
                          </Badge>
                          <Button size="sm" variant="outline">View</Button>
                        </div>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
        )}

        {activeView === 'ai-assistant' && (
          <div className="space-y-6">
            <h2 className="text-2xl font-bold text-gray-900">AI Assistant</h2>
            
            <div className="grid grid-cols-3 gap-6">
              <Card className="cursor-pointer hover:shadow-lg transition-shadow">
                <CardHeader>
                  <CardTitle>Draft Proposal</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-gray-600 mb-4">Generate proposal from similar past work</p>
                  <Button size="sm" fullWidth>Start Drafting</Button>
                </CardContent>
              </Card>

              <Card className="cursor-pointer hover:shadow-lg transition-shadow">
                <CardHeader>
                  <CardTitle>Status Report</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-gray-600 mb-4">Auto-generate project status reports</p>
                  <Button size="sm" fullWidth>Generate Report</Button>
                </CardContent>
              </Card>

              <Card className="cursor-pointer hover:shadow-lg transition-shadow">
                <CardHeader>
                  <CardTitle>Knowledge Search</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-gray-600 mb-4">Search across all projects and documents</p>
                  <Button size="sm" fullWidth>Search</Button>
                </CardContent>
              </Card>
            </div>

            <Card>
              <CardHeader>
                <CardTitle>Ask AI</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  <Input
                    placeholder="Ask about projects, proposals, or metrics..."
                    value={aiQuestion}
                    onChange={(e) => setAiQuestion(e.target.value)}
                    fullWidth
                  />
                  <Button onClick={handleAskAI} isLoading={isLoading} disabled={!aiQuestion.trim()}>
                    Ask AI
                  </Button>
                  
                  {aiResponse && (
                    <div className="mt-4 p-4 bg-blue-50 rounded-lg">
                      <p className="text-sm font-medium text-blue-900 mb-2">AI Response:</p>
                      <p className="text-sm text-blue-800">{aiResponse}</p>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>
        )}

        {activeView === 'projects' && (
          <div>
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-2xl font-bold text-gray-900">Projects</h2>
              <Button>New Project</Button>
            </div>
            <Card>
              <CardContent>
                <p className="text-gray-600">Project list view</p>
              </CardContent>
            </Card>
          </div>
        )}

        {activeView === 'proposals' && (
          <div>
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-2xl font-bold text-gray-900">Proposals</h2>
              <Button>Draft New Proposal (AI)</Button>
            </div>
            <Card>
              <CardContent>
                <p className="text-gray-600">Proposal list view</p>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
